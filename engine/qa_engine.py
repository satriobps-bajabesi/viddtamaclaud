"""Automated QA checks: structure preflight, audio audit, flash/black/strip detector & contact sheet."""

from __future__ import annotations
import json
import subprocess
import wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ALLOWED_BACKGROUNDS = {"pos_ronda", "empang_galatama", "kampus_kamar", "panggung_juara", "phone_notif"}
REQUIRED_FILES = [
    ".github/workflows/render_video.yml",
    "requirements.txt",
    "README.md",
    "build_all.py",
    "build_audio.py",
    "build_video.py",
    "qa_check.py",
    "config/story.json",
    "config/voices.json",
    "config/pronunciation.json",
    "engine/__init__.py",
    "engine/audio_gen.py",
    "engine/sfx_gen.py",
    "engine/timeline.py",
    "engine/video_render.py",
    "engine/qa_engine.py",
    "renderer/index.html",
    "renderer/scene_engine.js",
]


def run_preflight(root: Path) -> dict:
    missing = [f for f in REQUIRED_FILES if not (root / f).is_file()]
    errors: list[str] = []
    if missing:
        errors.append(f"File wajib hilang: {missing}")

    story = json.loads((root / "config" / "story.json").read_text(encoding="utf-8"))
    voices = json.loads((root / "config" / "voices.json").read_text(encoding="utf-8"))
    json.loads((root / "config" / "pronunciation.json").read_text(encoding="utf-8"))

    speakers = set(voices.get("characters", {}).keys())
    for sc in story.get("scenes", []):
        if sc.get("background") not in ALLOWED_BACKGROUNDS:
            errors.append(f"Background tidak dikenal di {sc.get('id')}: {sc.get('background')}")
        for ln in sc.get("lines", []):
            if ln.get("speaker") not in speakers:
                errors.append(f"Speaker '{ln.get('speaker')}' tidak ada di voices.json (scene {sc.get('id')})")

    return {
        "ok": len(errors) == 0,
        "file_count_present": len(REQUIRED_FILES) - len(missing),
        "scene_count": len(story.get("scenes", [])),
        "errors": errors,
    }


def analyze_wav(wav_path: Path) -> dict:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n = wf.getnframes()
        ch = wf.getnchannels()
        raw = np.frombuffer(wf.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        raw = raw.reshape(-1, ch).mean(axis=1)
    dur = n / float(sr)
    peak = float(np.max(np.abs(raw))) if raw.size else 0.0
    rms = float(np.sqrt(np.mean(raw * raw))) if raw.size else 0.0
    has_nan = bool(np.isnan(raw).any() or np.isinf(raw).any())

    # Longest silence > 2.2s (using 50ms windows)
    win = max(1, int(0.05 * sr))
    n_win = raw.size // win
    max_sil_sec = 0.0
    if n_win > 0:
        blocks = raw[:n_win * win].reshape(n_win, win)
        blk_rms = np.sqrt(np.mean(blocks * blocks, axis=1))
        cur = 0
        for val in blk_rms:
            if val < 0.004:
                cur += 1
                max_sil_sec = max(max_sil_sec, cur * 0.05)
            else:
                cur = 0

    warnings: list[str] = []
    if peak >= 0.99:
        warnings.append(f"Audio mendekati clipping (peak={peak:.3f})")
    if max_sil_sec > 2.2:
        warnings.append(f"Ada jeda hening panjang: {max_sil_sec:.2f}s")
    if dur < 10.0:
        warnings.append(f"Durasi audio sangat pendek: {dur:.2f}s")

    return {
        "ok": (not has_nan) and peak < 0.995 and dur > 1.0,
        "duration_sec": round(dur, 3),
        "sample_rate": sr,
        "peak": round(peak, 4),
        "rms": round(rms, 4),
        "max_silence_sec": round(max_sil_sec, 2),
        "has_nan": has_nan,
        "warnings": warnings,
    }


def _probe_video(video_path: Path) -> dict:
    cmd = [
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(video_path)
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def _sample_frames_rgb(video_path: Path, sample_w: int = 180, sample_h: int = 320, fps_probe: float = 4.0) -> np.ndarray:
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(video_path),
        "-vf", f"fps={fps_probe},scale={sample_w}:{sample_h}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
    ]
    res = subprocess.run(cmd, capture_output=True, check=True)
    arr = np.frombuffer(res.stdout, dtype=np.uint8)
    frame_sz = sample_w * sample_h * 3
    count = arr.size // frame_sz
    if count == 0:
        return np.zeros((0, sample_h, sample_w, 3), dtype=np.uint8)
    return arr[:count * frame_sz].reshape(count, sample_h, sample_w, 3)


def make_contact_sheet_from_frames(
    frames: list[tuple[str, Image.Image]],
    out_path: Path,
    cols: int = 4,
    tile_w: int = 270,
    tile_h: int = 480,
) -> Path:
    if not frames:
        raise ValueError("Tidak ada frame untuk contact sheet")
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tile_w, rows * tile_h), (18, 22, 30))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 18)
    except Exception:
        font = ImageFont.load_default()

    for idx, (label, img) in enumerate(frames):
        r, c = divmod(idx, cols)
        tile = img.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        sheet.paste(tile, (c * tile_w, r * tile_h))
        x0, y0 = c * tile_w, r * tile_h
        draw.rectangle([x0 + 6, y0 + 6, x0 + tile_w - 6, y0 + 36], fill=(12, 16, 24))
        draw.text((x0 + 12, y0 + 11), label, fill=(248, 250, 252), font=font)
        draw.rectangle([x0, y0, x0 + tile_w - 1, y0 + tile_h - 1], outline=(56, 70, 92), width=2)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, "PNG")
    return out_path


def _extract_contact_frames(video_path: Path, timeline: dict, count: int = 12) -> list[tuple[str, Image.Image]]:
    dur = float(timeline["meta"]["duration_sec"])
    scenes = timeline["scenes"]
    items: list[tuple[str, Image.Image]] = []
    # Pick 1 midpoint per scene (up to 11) + 1 final end-card frame
    picks: list[tuple[float, str]] = []
    for sc in scenes:
        t_mid = min(max(0.05, sc["start"] + sc["duration"] * 0.55), max(0.05, dur - 0.1))
        picks.append((t_mid, f"{t_mid:05.1f}s {sc['id']}"))
    if len(picks) < count:
        picks.append((max(0.05, dur - 0.45), f"{max(0.05, dur - 0.45):05.1f}s end_card"))
    picks = picks[:count]

    w_out, h_out = 270, 480
    for t_sec, label in picks:
        cmd = [
            "ffmpeg", "-v", "error", "-ss", f"{t_sec:.3f}", "-i", str(video_path),
            "-frames:v", "1", "-vf", f"scale={w_out}:{h_out}",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
        ]
        res = subprocess.run(cmd, capture_output=True)
        if res.returncode == 0 and len(res.stdout) == w_out * h_out * 3:
            img = Image.frombytes("RGB", (w_out, h_out), res.stdout)
            items.append((label, img))
    return items


def analyze_video(
    video_path: Path,
    timeline: dict,
    out_report_path: Path,
    out_contact_sheet_path: Path,
) -> dict:
    info = _probe_video(video_path)
    v_stream = next(s for s in info["streams"] if s["codec_type"] == "video")
    a_stream = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    v_dur = float(v_stream.get("duration") or info["format"]["duration"])
    expected_dur = float(timeline["meta"]["duration_sec"])
    drift = abs(v_dur - expected_dur)

    frames = _sample_frames_rgb(video_path, sample_w=180, sample_h=320, fps_probe=4.0)
    luma = frames.mean(axis=(1, 2, 3)) if frames.size else np.zeros(0)

    black_frames = [int(i) for i, lv in enumerate(luma) if lv < 12.0]

    flash_frames: list[int] = []
    for i in range(1, max(0, luma.size - 1)):
        prev_v, cur_v, next_v = float(luma[i - 1]), float(luma[i]), float(luma[i + 1])
        if abs(cur_v - prev_v) > 60 and abs(cur_v - next_v) > 60 and abs(prev_v - next_v) < 28:
            flash_frames.append(int(i))

    # Black strip detector on outer 10px border bands (at 180x320 ~ 60px@1080p)
    strip_flags: list[str] = []
    if frames.size:
        top_dark = float(np.mean(frames[:, :10, :, :].mean(axis=(1, 2, 3)) < 8.0))
        bot_dark = float(np.mean(frames[:, -10:, :, :].mean(axis=(1, 2, 3)) < 8.0))
        left_dark = float(np.mean(frames[:, :, :10, :].mean(axis=(1, 2, 3)) < 8.0))
        right_dark = float(np.mean(frames[:, :, -10:, :].mean(axis=(1, 2, 3)) < 8.0))
        for side, ratio in [("top", top_dark), ("bottom", bot_dark), ("left", left_dark), ("right", right_dark)]:
            if ratio > 0.35:
                strip_flags.append(f"Strip hitam terdeteksi di sisi {side} ({ratio*100:.0f}% frame)")

    items = _extract_contact_frames(video_path, timeline, count=12)
    if items:
        make_contact_sheet_from_frames(items, out_contact_sheet_path, cols=4)

    warnings: list[str] = list(strip_flags)
    if drift > 0.35:
        warnings.append(f"Selisih durasi video vs audio: {drift:.2f}s")
    if black_frames:
        warnings.append(f"Terdeteksi {len(black_frames)} black frame (sample idx: {black_frames[:5]})")
    if flash_frames:
        warnings.append(f"Terdeteksi {len(flash_frames)} flash frame (sample idx: {flash_frames[:5]})")
    if a_stream is None:
        warnings.append("Stream audio tidak ditemukan di MP4!")

    report = {
        "ok": (a_stream is not None) and (len(black_frames) == 0) and (len(flash_frames) == 0) and (len(strip_flags) == 0),
        "video_path": str(video_path),
        "resolution": f"{v_stream['width']}x{v_stream['height']}",
        "video_duration_sec": round(v_dur, 3),
        "expected_duration_sec": round(expected_dur, 3),
        "duration_drift_sec": round(drift, 3),
        "sampled_frames": int(frames.shape[0]),
        "black_frames": black_frames,
        "flash_frames": flash_frames,
        "strip_issues": strip_flags,
        "has_audio_stream": a_stream is not None,
        "tts_fallback_lines": int(timeline["meta"].get("tts_fallback_lines", 0)),
        "warnings": warnings,
    }
    out_report_path.parent.mkdir(parents=True, exist_ok=True)
    out_report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report
