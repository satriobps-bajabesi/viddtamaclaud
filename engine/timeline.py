"""Build frame-accurate timeline.json, balanced 2-line subtitles, and master_audio.wav."""

from __future__ import annotations
import json
import math
from pathlib import Path
import numpy as np

from .audio_gen import extract_mouth_envelope, synthesize_line, write_wav_mono16
from .sfx_gen import mix_audio_bed


def _balance_pair(words: list[str], max_chars: int) -> list[str]:
    text = " ".join(words)
    if len(text) <= max_chars:
        return [text]
    best_split = None
    best_score = 10**9
    for i in range(1, len(words)):
        l1 = " ".join(words[:i])
        l2 = " ".join(words[i:])
        if len(l1) <= max_chars and len(l2) <= max_chars:
            # Prefer visually balanced lines without 1-word orphan on line 2
            orphan_penalty = 18 if len(words[i:]) == 1 and len(words) > 2 else 0
            score = abs(len(l1) - len(l2)) + orphan_penalty
            if score < best_score:
                best_score = score
                best_split = [l1, l2]
    if best_split:
        return best_split
    # Fallback greedy cut into 2 lines
    mid = max(1, len(words) // 2)
    return [" ".join(words[:mid]), " ".join(words[mid:])]


def wrap_two_line_chunks(text: str, max_chars_per_line: int = 28) -> list[list[str]]:
    """Split arbitrary sentence into subtitle beats, each strictly <= 2 balanced lines."""
    clean = " ".join(text.split())
    words = clean.split(" ")
    if not words:
        return [[""]]
    if len(clean) <= max_chars_per_line:
        return [[clean]]

    cap_beat = max_chars_per_line * 2 - 2
    if len(clean) <= cap_beat:
        return [_balance_pair(words, max_chars_per_line)]

    beats: list[list[str]] = []
    cur: list[str] = []
    for w in words:
        trial = " ".join(cur + [w])
        if len(trial) <= cap_beat or not cur:
            cur.append(w)
            # Prefer breaking nicely after sentence punctuation if beat is already substantial
            if w.endswith((".", "!", "?")) and len(" ".join(cur)) >= max_chars_per_line * 0.9:
                beats.append(_balance_pair(cur, max_chars_per_line))
                cur = []
        else:
            beats.append(_balance_pair(cur, max_chars_per_line))
            cur = [w]
    if cur:
        beats.append(_balance_pair(cur, max_chars_per_line))
    return beats


def build_audio_and_timeline(
    root: Path,
    fps: int = 30,
    allow_tts_fallback: bool = False,
    sr: int = 44100,
) -> dict:
    config_dir = root / "config"
    build_dir = root / "build"
    build_dir.mkdir(parents=True, exist_ok=True)

    story = json.loads((config_dir / "story.json").read_text(encoding="utf-8"))
    voices = json.loads((config_dir / "voices.json").read_text(encoding="utf-8"))
    pron = json.loads((config_dir / "pronunciation.json").read_text(encoding="utf-8"))

    meta = story["meta"]
    meta_fps = int(fps or meta.get("fps", 30))
    line_gap = float(meta.get("line_gap_sec", 0.14))
    pad_in = float(meta.get("scene_pad_in_sec", 0.12))
    pad_out = float(meta.get("scene_pad_out_sec", 0.18))
    max_chars = int(meta.get("subtitle_max_chars_per_line", 28))
    char_map = voices["characters"]

    voice_pieces: list[np.ndarray] = []
    timeline_scenes: list[dict] = []
    all_lines: list[dict] = []
    subtitle_events: list[dict] = []
    sfx_events: list[dict] = []
    fallback_count = 0

    cursor_sec = 0.0
    scenes = story["scenes"]

    for s_idx, sc in enumerate(scenes):
        sc_start = cursor_sec
        sc_pad_out = pad_out + (1.1 if s_idx == len(scenes) - 1 else 0.0)

        # Head scene padding
        head_s = pad_in
        voice_pieces.append(np.zeros(int(round(head_s * sr)), dtype=np.float32))
        cursor_sec += head_s

        # Scene-level SFX
        for sfx in sc.get("sfx", []):
            sfx_events.append({
                "name": sfx["name"],
                "time": round(sc_start + float(sfx.get("offset", 0.0)), 4),
                "gain": float(sfx.get("gain", 0.35)),
            })

        sc_lines: list[dict] = []
        for l_idx, ln in enumerate(sc.get("lines", [])):
            spk = ln["speaker"]
            profile = char_map[spk]
            disp_text = ln["text"].strip()
            tts_override = ln.get("tts_text")

            pcm, used_fb, spoken_dbg, _ = synthesize_line(
                display_text=disp_text,
                tts_override=tts_override,
                profile=profile,
                pronunciation_cfg=pron,
                sr=sr,
                allow_fallback=allow_tts_fallback,
            )
            if used_fb:
                fallback_count += 1

            line_start = cursor_sec
            line_dur = pcm.size / float(sr)
            line_end = line_start + line_dur
            voice_pieces.append(pcm)

            # Line-level SFX cues
            for sfx in ln.get("sfx", []):
                sfx_events.append({
                    "name": sfx["name"],
                    "time": round(line_start + float(sfx.get("offset", 0.0)), 4),
                    "gain": float(sfx.get("gain", 0.35)),
                })

            mouth_env = extract_mouth_envelope(pcm, sr=sr, fps=meta_fps)

            # Split into 2-line balanced subtitle chunks proportional to text length
            chunks = wrap_two_line_chunks(disp_text, max_chars_per_line=max_chars)
            weights = [max(1, len(" ".join(c))) for c in chunks]
            total_w = float(sum(weights))
            c_cur = line_start
            for c_i, (lines_arr, w) in enumerate(zip(chunks, weights)):
                c_dur = line_dur * (w / total_w)
                c_end = line_end if c_i == len(chunks) - 1 else c_cur + c_dur
                subtitle_events.append({
                    "start": round(c_cur, 4),
                    "end": round(c_end, 4),
                    "speaker": spk,
                    "display_name": profile["display_name"],
                    "badge_color": profile["badge_color"],
                    "text_color": profile["text_color"],
                    "lines": lines_arr,
                })
                c_cur = c_end

            line_entry = {
                "scene_id": sc["id"],
                "line_idx": l_idx,
                "speaker": spk,
                "display_name": profile["display_name"],
                "text": disp_text,
                "spoken_tts": spoken_dbg,
                "used_fallback": used_fb,
                "start": round(line_start, 4),
                "end": round(line_end, 4),
                "duration": round(line_dur, 4),
                "expr": ln.get("expr"),
                "pose": ln.get("pose"),
                "focus": ln.get("focus"),
                "camera": ln.get("camera"),
                "mouth_env": mouth_env,
            }
            sc_lines.append(line_entry)
            all_lines.append(line_entry)

            cursor_sec = line_end
            if l_idx < len(sc.get("lines", [])) - 1:
                voice_pieces.append(np.zeros(int(round(line_gap * sr)), dtype=np.float32))
                cursor_sec += line_gap

        # Tail scene padding
        voice_pieces.append(np.zeros(int(round(sc_pad_out * sr)), dtype=np.float32))
        cursor_sec += sc_pad_out

        timeline_scenes.append({
            "id": sc["id"],
            "title": sc.get("title", sc["id"]),
            "start": round(sc_start, 4),
            "end": round(cursor_sec, 4),
            "duration": round(cursor_sec - sc_start, 4),
            "background": sc["background"],
            "time_of_day": sc.get("time_of_day", "morning"),
            "transition": sc.get("transition", "slide_left"),
            "camera": sc.get("camera", {"zoom": 1.0, "pan_x": 0, "pan_y": 0}),
            "banner": sc.get("banner"),
            "banner_end": sc.get("banner_end"),
            "phone_ui": sc.get("phone_ui"),
            "props": sc.get("props", []),
            "characters": sc.get("characters", []),
            "lines": sc_lines,
        })

    voice_track = np.concatenate(voice_pieces) if voice_pieces else np.zeros(sr, dtype=np.float32)
    total_sec = voice_track.size / float(sr)
    total_frames = int(math.ceil(total_sec * meta_fps))
    exact_samples = int(round((total_frames / float(meta_fps)) * sr))
    if voice_track.size < exact_samples:
        voice_track = np.pad(voice_track, (0, exact_samples - voice_track.size))
    else:
        voice_track = voice_track[:exact_samples]

    mixed = mix_audio_bed(
        voice_track=voice_track,
        sfx_events=sfx_events,
        total_samples=exact_samples,
        sr=sr,
        bgm_gain=float(meta.get("bgm_gain", 0.16)),
        bgm_duck_gain=float(meta.get("bgm_duck_gain", 0.045)),
    )

    wav_path = build_dir / "master_audio.wav"
    write_wav_mono16(wav_path, mixed, sr=sr)

    timeline = {
        "meta": {
            "title": meta["title"],
            "subtitle": meta.get("subtitle", ""),
            "creator": meta.get("creator", "bajabesi"),
            "width": int(meta.get("width", 1080)),
            "height": int(meta.get("height", 1920)),
            "fps": meta_fps,
            "sample_rate": sr,
            "duration_sec": round(total_frames / float(meta_fps), 4),
            "total_frames": total_frames,
            "tts_fallback_lines": fallback_count,
            "subtitle_max_chars_per_line": max_chars,
        },
        "scenes": timeline_scenes,
        "lines": all_lines,
        "subtitles": subtitle_events,
        "sfx": sfx_events,
    }

    tl_path = build_dir / "timeline.json"
    tl_path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return timeline
