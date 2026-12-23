#!/usr/bin/env python3
"""Audio-first generator: Indonesian TTS (edge-tts + gTTS fallback), procedural SFX & continuous BGM -> build/timeline.json."""
import asyncio
import json
import math
import os
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = ROOT / "build"
AUDIO_DIR = BUILD_DIR / "audio"
LINES_DIR = AUDIO_DIR / "lines"
SCENES_AUDIO_DIR = AUDIO_DIR / "scenes"
SR = 24000


def write_wav(path: Path, samples: np.ndarray, sr: int = SR):
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -0.98, 0.98)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        n = wf.getnframes()
        data = wf.readframes(n)
        ch = wf.getnchannels()
        arr = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
        if ch > 1:
            arr = arr.reshape(-1, ch).mean(axis=1)
        return arr


def mp3_to_wav(mp3_path: Path, wav_path: Path):
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(mp3_path),
        "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le",
        str(wav_path),
    ]
    subprocess.run(cmd, check=True)


async def _edge_tts_save(text: str, voice: str, rate: str, pitch: str, volume: str, out_mp3: Path):
    import edge_tts
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch, volume=volume)
    await comm.save(str(out_mp3))


def synthesize_line(text: str, voice_cfg: dict, out_wav: Path):
    """Try edge-tts (with retries), fallback to gTTS Indonesian, else silent stub sized by text length."""
    tmp_mp3 = out_wav.with_suffix(".mp3")
    last_err = None
    for attempt in range(3):
        try:
            asyncio.run(
                _edge_tts_save(
                    text=text,
                    voice=voice_cfg.get("edge_voice", "id-ID-ArdiNeural"),
                    rate=voice_cfg.get("rate", "+0%"),
                    pitch=voice_cfg.get("pitch", "+0Hz"),
                    volume=voice_cfg.get("volume", "+0%"),
                    out_mp3=tmp_mp3,
                )
            )
            if tmp_mp3.exists() and tmp_mp3.stat().st_size > 200:
                mp3_to_wav(tmp_mp3, out_wav)
                tmp_mp3.unlink(missing_ok=True)
                return "edge-tts"
        except Exception as e:
            last_err = e
            time.sleep(0.8 * (attempt + 1))

    # Fallback: gTTS Indonesian
    try:
        from gtts import gTTS
        tts = gTTS(text=text, lang="id", slow=False)
        tts.save(str(tmp_mp3))
        if tmp_mp3.exists() and tmp_mp3.stat().st_size > 200:
            mp3_to_wav(tmp_mp3, out_wav)
            tmp_mp3.unlink(missing_ok=True)
            return "gtts"
    except Exception as e:
        last_err = e

    # Offline fallback stub so script tests never crash without internet
    print(f"[WARN] TTS unavailable ({last_err}); creating placeholder tone/silence for: {text[:40]}")
    est_dur = max(1.4, len(text.split()) * 0.36)
    write_wav(out_wav, np.zeros(int(est_dur * SR), dtype=np.float32))
    return "offline-stub"


def _noise(n: int, seed: int = 1) -> np.ndarray:
    return np.random.default_rng(seed).standard_normal(n).astype(np.float32)


def _moving_avg(x: np.ndarray, k: int) -> np.ndarray:
    if k <= 1:
        return x
    ker = np.ones(k, dtype=np.float32) / float(k)
    return np.convolve(x, ker, mode="same")


def make_sfx(sfx_type: str, dur_s: float = 1.0, seed: int = 7) -> np.ndarray:
    """Procedural cartoon comedy SFX generator in pure numpy."""
    n = max(1, int(dur_s * SR))
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(seed)

    if sfx_type == "stove_whoosh":
        d = int(0.85 * SR)
        tt = np.arange(d, dtype=np.float32) / SR
        env = np.sin(np.pi * np.clip(tt / 0.85, 0, 1)) ** 0.7
        nz = _moving_avg(_noise(d, seed), 22)
        low = np.sin(2 * np.pi * (85 + 90 * np.exp(-tt * 4)) * tt) * np.exp(-tt * 3.5)
        return (nz * env * 1.4 + low * 0.45).astype(np.float32)

    if sfx_type == "stove_click_whoosh":
        click_d = int(0.06 * SR)
        tc = np.arange(click_d, dtype=np.float32) / SR
        click = np.sin(2 * np.pi * 2400 * tc) * np.exp(-tc * 110) * 0.7
        gap = np.zeros(int(0.16 * SR), dtype=np.float32)
        whoosh = make_sfx("stove_whoosh", 0.85, seed + 1)
        return np.concatenate([click, gap, whoosh]).astype(np.float32)

    if sfx_type == "sizzle_bed":
        nz = _noise(n, seed)
        # High-pass feel via diff
        hp = np.diff(nz, prepend=0.0)
        pops = (rng.random(n) > 0.9965).astype(np.float32) * rng.uniform(0.4, 1.0, n).astype(np.float32)
        pops = _moving_avg(pops, 5) * 4.0
        fade = np.minimum(1.0, t / 0.25) * np.minimum(1.0, (dur_s - t) / 0.25)
        return ((hp * 0.16 + pops * 0.45) * np.clip(fade, 0, 1)).astype(np.float32)

    if sfx_type == "clock_tick":
        out = np.zeros(min(n, int(2.6 * SR)), dtype=np.float32)
        for idx, start in enumerate([0.0, 0.55, 1.1, 1.65, 2.2]):
            i0 = int(start * SR)
            d = int(0.045 * SR)
            if i0 + d <= len(out):
                tt = np.arange(d, dtype=np.float32) / SR
                f = 1350.0 if idx % 2 == 0 else 1080.0
                out[i0:i0 + d] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 95) * 0.7
        return out

    if sfx_type == "key_clink":
        d = int(0.45 * SR)
        tt = np.arange(d, dtype=np.float32) / SR
        sig = (
            np.sin(2 * np.pi * 3100 * tt) * np.exp(-tt * 28) * 0.45
            + np.sin(2 * np.pi * 4280 * tt) * np.exp(-tt * 34) * 0.35
            + np.sin(2 * np.pi * 5120 * tt) * np.exp(-tt * 42) * 0.22
        )
        return sig.astype(np.float32)

    if sfx_type == "starter_fail":
        out = np.zeros(int(1.05 * SR), dtype=np.float32)
        for p in range(5):
            i0 = int(p * 0.18 * SR)
            d = int(0.13 * SR)
            tt = np.arange(d, dtype=np.float32) / SR
            f0 = 110 + (p % 2) * 18
            chug = np.sign(np.sin(2 * np.pi * f0 * tt)) * 0.25 + _moving_avg(_noise(d, seed + p), 8) * 0.5
            env = np.sin(np.pi * tt / 0.13)
            out[i0:i0 + d] += chug * env
        return out * 0.85

    if sfx_type == "bulb_ding":
        d = int(0.9 * SR)
        tt = np.arange(d, dtype=np.float32) / SR
        return (
            np.sin(2 * np.pi * 1760 * tt) * np.exp(-tt * 6.5) * 0.5
            + np.sin(2 * np.pi * 3520 * tt) * np.exp(-tt * 10.0) * 0.22
        ).astype(np.float32)

    if sfx_type == "engine_jreng":
        d = int(1.65 * SR)
        tt = np.arange(d, dtype=np.float32) / SR
        freq = np.where(tt < 0.45, 72 + tt * 240, 180 - 95 * np.clip((tt - 0.45) / 0.9, 0, 1))
        phase = 2 * np.pi * np.cumsum(freq) / SR
        raw = np.tanh(np.sin(phase) * 2.6 + np.sin(phase * 2.0) * 1.1) * 0.45
        noise = _moving_avg(_noise(d, seed), 10) * 0.3
        env = np.minimum(1.0, tt / 0.06) * np.exp(-np.maximum(0.0, tt - 0.55) * 2.0)
        return ((raw + noise) * env).astype(np.float32)

    if sfx_type == "oil_pour":
        d = int(1.35 * SR)
        tt = np.arange(d, dtype=np.float32) / SR
        mod = 0.55 + 0.45 * np.sin(2 * np.pi * 9.5 * tt)
        glug = np.sin(2 * np.pi * (320 + 180 * mod) * tt) * 0.28 * mod
        nz = _moving_avg(_noise(d, seed), 14) * 0.28
        env = np.sin(np.pi * tt / 1.35) ** 0.5
        return ((glug + nz) * env).astype(np.float32)

    if sfx_type == "scooter_cruise":
        freq = 92 + 12 * np.sin(2 * np.pi * 0.7 * t)
        phase = 2 * np.pi * np.cumsum(freq) / SR
        hum = np.tanh(np.sin(phase) * 1.8) * 0.24
        air = _moving_avg(_noise(n, seed), 16) * 0.14
        env = np.sin(np.pi * np.clip(t / max(dur_s, 0.1), 0, 1)) ** 0.4
        return ((hum + air) * env).astype(np.float32)

    if sfx_type == "sniff_pop":
        out = np.zeros(int(0.75 * SR), dtype=np.float32)
        for st in (0.0, 0.28):
            i0 = int(st * SR)
            d = int(0.16 * SR)
            tt = np.arange(d, dtype=np.float32) / SR
            nz = np.diff(_moving_avg(_noise(d, seed + i0), 5), prepend=0.0)
            env = np.sin(np.pi * tt / 0.16) ** 0.8
            out[i0:i0 + d] += nz * env * 1.2
        return out

    if sfx_type == "wrench_clink":
        d = int(0.55 * SR)
        tt = np.arange(d, dtype=np.float32) / SR
        return (
            np.sin(2 * np.pi * 2240 * tt) * np.exp(-tt * 20) * 0.48
            + np.sin(2 * np.pi * 3890 * tt) * np.exp(-tt * 28) * 0.30
        ).astype(np.float32)

    if sfx_type == "oil_sloop":
        d = int(1.15 * SR)
        tt = np.arange(d, dtype=np.float32) / SR
        f = 580 * np.exp(-tt * 2.4) + 120 + 60 * np.sin(2 * np.pi * 14 * tt)
        ph = 2 * np.pi * np.cumsum(f) / SR
        sig = np.sin(ph) * 0.42 + _moving_avg(_noise(d, seed), 18) * 0.26
        env = np.minimum(1.0, tt / 0.08) * np.exp(-tt * 1.4)
        return (sig * env).astype(np.float32)

    if sfx_type == "teng_sting":
        d = int(1.8 * SR)
        tt = np.arange(d, dtype=np.float32) / SR
        # Dramatic metallic gong + low impact boom
        sig = (
            np.sin(2 * np.pi * 146.8 * tt) * np.exp(-tt * 2.1) * 0.52
            + np.sin(2 * np.pi * 293.6 * tt) * np.exp(-tt * 2.6) * 0.34
            + np.sin(2 * np.pi * 415.3 * tt) * np.exp(-tt * 3.2) * 0.24
            + np.sin(2 * np.pi * 782.0 * tt) * np.exp(-tt * 5.0) * 0.20
            + np.tanh(np.sin(2 * np.pi * 68 * tt) * 2.0) * np.exp(-tt * 4.5) * 0.45
        )
        return sig.astype(np.float32)

    if sfx_type == "cricket_kriiuk":
        d = int(2.2 * SR)
        tt = np.arange(d, dtype=np.float32) / SR
        out = np.zeros(d, dtype=np.float32)
        for st in (0.15, 0.72, 1.38):
            i0 = int(st * SR)
            cd = int(0.32 * SR)
            if i0 + cd <= d:
                tc = np.arange(cd, dtype=np.float32) / SR
                chirp_env = (np.sin(2 * np.pi * 32 * tc) > 0).astype(np.float32) * np.sin(np.pi * tc / 0.32)
                tone = np.sin(2 * np.pi * 4250 * tc) * 0.32 + np.sin(2 * np.pi * 8500 * tc) * 0.1
                out[i0:i0 + cd] += tone * chirp_env
        return out

    return np.zeros(n, dtype=np.float32)


def make_quirky_bgm(total_s: float) -> np.ndarray:
    """Light playful sneaky marimba + upright bass comedy loop (C major quirky groove)."""
    n = int(math.ceil(total_s * SR))
    out = np.zeros(n, dtype=np.float32)
    bpm = 116.0
    beat = 60.0 / bpm
    half = beat * 0.5

    # 8-bar playful comedic progression
    melody = [
        (523.25, 0.5), (659.25, 0.5), (587.33, 0.5), (493.88, 0.5),
        (523.25, 1.0), (392.00, 0.5), (440.00, 0.5),
        (493.88, 0.5), (587.33, 0.5), (523.25, 0.5), (440.00, 0.5),
        (392.00, 1.0), (0.0, 1.0),
        (523.25, 0.5), (659.25, 0.5), (783.99, 0.5), (659.25, 0.5),
        (698.46, 0.5), (587.33, 0.5), (523.25, 1.0),
        (440.00, 0.5), (523.25, 0.5), (587.33, 0.5), (659.25, 0.5),
        (523.25, 1.5), (0.0, 0.5),
    ]
    bass_notes = [130.81, 130.81, 196.00, 196.00, 146.83, 196.00, 130.81, 196.00]

    def add_marimba(start_s: float, freq: float, amp: float = 0.20, decay: float = 9.0):
        if freq <= 0:
            return
        i0 = int(start_s * SR)
        d = min(int(0.45 * SR), n - i0)
        if d <= 0:
            return
        tt = np.arange(d, dtype=np.float32) / SR
        w = (
            np.sin(2 * np.pi * freq * tt) * np.exp(-tt * decay)
            + 0.25 * np.sin(2 * np.pi * freq * 3.0 * tt) * np.exp(-tt * (decay * 2.2))
        )
        out[i0:i0 + d] += w * amp

    def add_bass(start_s: float, freq: float, amp: float = 0.24):
        i0 = int(start_s * SR)
        d = min(int(0.50 * SR), n - i0)
        if d <= 0:
            return
        tt = np.arange(d, dtype=np.float32) / SR
        w = np.sin(2 * np.pi * freq * tt) * np.exp(-tt * 6.0) + 0.15 * np.sin(2 * np.pi * freq * 2 * tt) * np.exp(-tt * 10.0)
        out[i0:i0 + d] += w * amp

    cur = 0.0
    while cur < total_s:
        bar_start = cur
        for freq, beats_len in melody:
            if cur >= total_s:
                break
            add_marimba(cur, freq, amp=0.18, decay=11.0)
            cur += beats_len * beat
        # Add pizzicato bass on beats inside the loop
        t_b = bar_start
        bi = 0
        while t_b < min(cur, total_s):
            add_bass(t_b, bass_notes[bi % len(bass_notes)], amp=0.22)
            # Soft shaker tick on off-beat
            i_sh = int((t_b + half) * SR)
            sd = min(int(0.03 * SR), n - i_sh)
            if sd > 0:
                out[i_sh:i_sh + sd] += _noise(sd, bi + 99) * np.exp(-np.arange(sd) / SR * 120) * 0.045
            t_b += beat
            bi += 1
    return out


def mix_at(dst: np.ndarray, src: np.ndarray, offset_s: float, gain: float = 1.0):
    i0 = max(0, int(offset_s * SR))
    if i0 >= len(dst):
        return
    m = min(len(src), len(dst) - i0)
    dst[i0:i0 + m] += src[:m] * gain


def trim_silence(path: Path, pad_s: float = 0.04):
    """Buang hening di awal/akhir hasil TTS supaya subtitle & animasi pas."""
    a = read_wav(path)
    loud = np.flatnonzero(np.abs(a) > 0.012)
    if len(loud):
        pad = int(pad_s * SR)
        write_wav(path, a[max(0, loud[0] - pad):loud[-1] + pad])


def compute_cues(sid: str, dur: float, lines: list) -> dict:
    """Satu sumber waktu (detik) untuk animasi DAN efek suara."""
    r = lambda x: round(dur * x, 3)
    end0 = lines[0]["end_rel"] if lines else dur
    if sid == "scene_02_zombie":
        return {"cut_cooker": r(.42), "key": r(.58), "cut_shoes": r(.75)}
    if sid == "scene_03_problem":
        return {"start1": r(.22), "start2": r(.56)}
    if sid == "scene_04_idea":
        return {"bulb": r(.12), "cut": r(.45), "ignite": r(.56)}
    if sid == "scene_05_miracle":
        jreng = max(r(.32), round(end0 - 1.6, 3))
        nod = lines[1]["start_rel"] if len(lines) > 1 else r(.8)
        return {"jreng": jreng, "nod": nod}
    if sid == "scene_06_habit_kitchen":
        return {"pour": r(.35)}
    if sid == "scene_07_habit_road":
        return {"sniff": r(.5)}
    if sid == "scene_08_workshop_intro":
        return {"wrench": r(.5)}
    if sid == "scene_09_reveal":
        teng = round(min(end0 + .35, dur - 1.0), 3)
        return {"pour": r(.08), "sniff": round(teng - 1.1, 3), "teng": teng}
    return {}


SFX_CUE = {
    ("scene_02_zombie", 1): "key",
    ("scene_03_problem", 0): "start1",
    ("scene_03_problem", 1): "start2",
    ("scene_04_idea", 0): "bulb",
    ("scene_04_idea", 1): "ignite",
    ("scene_05_miracle", 0): "jreng",
    ("scene_06_habit_kitchen", 0): "pour",
    ("scene_07_habit_road", 1): "sniff",
    ("scene_08_workshop_intro", 0): "wrench",
    ("scene_09_reveal", 0): "pour",
    ("scene_09_reveal", 1): "teng",
}


def build_audio_and_timeline():
    LINES_DIR.mkdir(parents=True, exist_ok=True)
    SCENES_AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    with open(ROOT / "story.json", encoding="utf-8") as f:
        story = json.load(f)
    voices = story["meta"]["voices"]

    timeline_scenes = []
    global_cursor = 0.0
    teng_global_s = None

    for sc in story["scenes"]:
        sid = sc["id"]
        lead_in = float(sc.get("lead_in", 0.2))
        tail_out = float(sc.get("tail_out", 0.3))
        line_entries = []
        cursor = lead_in

        for li, ln in enumerate(sc.get("lines", [])):
            spk = ln["speaker"]
            txt = ln["text"]
            pause_before = float(ln.get("pause_before", 0.0))
            cursor += pause_before
            wav_path = LINES_DIR / f"{sid}_line{li}_{spk}.wav"
            engine_used = synthesize_line(txt, voices[spk], wav_path)
            if engine_used == "offline-stub" and not os.environ.get("ALLOW_SILENT"):
                raise SystemExit("TTS gagal (edge-tts & gTTS). Video tidak boleh tanpa suara; coba jalankan ulang.")
            if engine_used != "offline-stub":
                trim_silence(wav_path)
            print(f"[TTS] {sid} baris {li}: {engine_used}")
            arr = read_wav(wav_path)
            dur = len(arr) / float(SR)
            line_entries.append({
                "index": li,
                "speaker": spk,
                "speaker_label": voices[spk].get("label", spk),
                "text": txt,
                "wav": str(wav_path.relative_to(ROOT)),
                "tts_engine": engine_used,
                "start_rel": round(cursor, 3),
                "end_rel": round(cursor + dur, 3),
                "duration": round(dur, 3),
            })
            cursor += dur

        if "fixed_duration" in sc:
            scene_dur = float(sc["fixed_duration"])
        else:
            scene_dur = max(2.2, round(cursor + tail_out, 3))

        # Bulatkan ke kelipatan 1/12 dtk agar panjang video = panjang audio
        scene_dur = math.ceil(scene_dur * 12 - 1e-6) / 12.0
        cues = compute_cues(sid, scene_dur, line_entries)
        teng_rel = cues.get("teng")
        if teng_rel is not None:
            teng_global_s = global_cursor + teng_rel

        entry = {
            **sc,
            "start_s": round(global_cursor, 3),
            "end_s": round(global_cursor + scene_dur, 3),
            "duration_s": round(scene_dur, 3),
            "line_timings": line_entries,
            "teng_rel": teng_rel,
            "cues": cues,
        }
        timeline_scenes.append(entry)
        global_cursor += scene_dur

    total_s = global_cursor
    bgm_full = make_quirky_bgm(total_s + 0.5)

    # Hard cut BGM dead to ZERO at teng_global_s (15ms micro-fade to avoid speaker pop)
    if teng_global_s is not None:
        cut_idx = int(teng_global_s * SR)
        fade_len = min(int(0.015 * SR), cut_idx)
        if fade_len > 0:
            bgm_full[cut_idx - fade_len:cut_idx] *= np.linspace(1.0, 0.0, fade_len, dtype=np.float32)
        bgm_full[cut_idx:] = 0.0

    # Mix per-scene WAV files (continuous BGM slice + ducking under speech + SFX + voiceover)
    for sc in timeline_scenes:
        sid = sc["id"]
        dur_s = sc["duration_s"]
        n = int(round(dur_s * SR))
        mix = np.zeros(n, dtype=np.float32)

        # Voice layer & ducking mask
        duck = np.ones(n, dtype=np.float32)
        for lt in sc["line_timings"]:
            v = read_wav(ROOT / lt["wav"])
            # Peak normalize voice gently
            pk = float(np.max(np.abs(v))) if len(v) else 0.0
            if pk > 0.01:
                v = v * (0.86 / pk)
            mix_at(mix, v, lt["start_rel"], gain=1.0)
            i0 = max(0, int((lt["start_rel"] - 0.08) * SR))
            i1 = min(n, int((lt["end_rel"] + 0.12) * SR))
            duck[i0:i1] = 0.42

        # BGM slice (silent if mode == 'silent')
        if sc.get("bgm_mode", "quirky") != "silent":
            g0 = int(round(sc["start_s"] * SR))
            bgm_slice = bgm_full[g0:g0 + n]
            if len(bgm_slice) < n:
                bgm_slice = np.pad(bgm_slice, (0, n - len(bgm_slice)))
            k = int(0.08 * SR)
            duck_smooth = np.convolve(np.pad(duck, k, mode="edge"), np.ones(k) / k, mode="same")[k:-k]
            mix += bgm_slice * duck_smooth * 0.42

        # SFX layer
        for idx, sfx_item in enumerate(sc.get("sfx", [])):
            stype = sfx_item["type"]
            gain = float(sfx_item.get("gain", 0.4))
            cue = SFX_CUE.get((sid, idx))
            if cue:
                off = float(sc["cues"][cue])
                if stype == "stove_click_whoosh":
                    off = max(0.0, off - 0.22)  # whoosh pas saat api menyala
            else:
                off = float(sfx_item.get("offset", 0.0))
            sdur = dur_s - off if sfx_item.get("duration") == "full" else 1.2
            s_arr = make_sfx(stype, dur_s=max(0.2, sdur), seed=100 + sc["order"] * 17 + idx)
            mix_at(mix, s_arr, off, gain=gain)

        # Prevent hard cut-to-black pop at end of Scene 11
        if sc.get("black_cut_tail"):
            tail_n = int(sc["black_cut_tail"] * SR)
            if tail_n < n:
                fade_n = min(int(0.04 * SR), n - tail_n)
                mix[n - tail_n - fade_n:n - tail_n] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
                mix[n - tail_n:] = 0.0

        # Soft limiter
        pk = float(np.max(np.abs(mix))) if len(mix) else 0.0
        if pk > 0.95:
            mix = mix * (0.94 / pk)

        out_wav = SCENES_AUDIO_DIR / f"{sid}.wav"
        write_wav(out_wav, mix, SR)
        sc["audio_wav"] = str(out_wav.relative_to(ROOT))

    timeline = {
        "meta": story["meta"],
        "sample_rate": SR,
        "total_duration_s": round(total_s, 3),
        "teng_global_s": round(teng_global_s, 3) if teng_global_s is not None else None,
        "scenes": timeline_scenes,
    }
    out_json = BUILD_DIR / "timeline.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=2)
    print(f"Timeline built: {len(timeline_scenes)} scenes, total {total_s:.2f}s (BGM cut at {teng_global_s})")


if __name__ == "__main__":
    build_audio_and_timeline()
