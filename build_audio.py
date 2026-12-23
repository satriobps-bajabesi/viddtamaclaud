import asyncio
import inspect
import json
import math
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

try:
    import edge_tts
except ImportError as exc:
    raise RuntimeError("edge-tts belum terinstall. Jalankan: pip install -r requirements.txt") from exc

ROOT = Path(__file__).resolve().parent.parent
CONFIG_SCRIPT = ROOT / "config" / "script.json"
CONFIG_VOICES = ROOT / "config" / "voices.json"
OUTPUT_DIR = ROOT / "output"
TMP_AUDIO = OUTPUT_DIR / "_tmp_audio"
SR = 48000


def require_ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("FFmpeg tidak ditemukan di PATH.")
    return path


def read_wav_mono(path: Path) -> Tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported sample width: {sw}")
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    return data, sr


def write_wav_mono(path: Path, samples: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -0.999, 0.999)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def soft_limit(samples: np.ndarray, limit_db: float = -1.5) -> np.ndarray:
    limit = 10.0 ** (limit_db / 20.0)
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    if peak <= limit:
        return samples
    # Gentle tanh soft limiter then exact ceiling clamp
    scaled = samples / (peak + 1e-9)
    # Apply knee only above 0.72 of peak
    k = 1.65
    y = np.tanh(scaled * k) / np.tanh(k)
    return y * limit


def rms_normalize(samples: np.ndarray, target_dbfs: float = -18.5, max_gain_db: float = 14.0) -> np.ndarray:
    if samples.size == 0:
        return samples
    active = np.abs(samples) > 0.012
    ref = samples[active] if np.count_nonzero(active) > int(0.05 * samples.size) else samples
    rms = float(np.sqrt(np.mean(ref ** 2) + 1e-12))
    if rms < 1e-5:
        return samples
    target = 10.0 ** (target_dbfs / 20.0)
    gain = target / rms
    max_gain = 10.0 ** (max_gain_db / 20.0)
    gain = min(gain, max_gain)
    out = samples * gain
    return soft_limit(out, limit_db=-2.0)


def apply_fade(samples: np.ndarray, fade_in_ms: float = 12.0, fade_out_ms: float = 18.0, sr: int = SR) -> np.ndarray:
    out = samples.copy()
    fi = min(int(sr * fade_in_ms / 1000.0), out.size // 3)
    fo = min(int(sr * fade_out_ms / 1000.0), out.size // 3)
    if fi > 1:
        out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 1:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return out


def trim_silence_np(samples: np.ndarray, sr: int = SR, thresh_db: float = -44.0, pad_ms: float = 28.0) -> np.ndarray:
    if samples.size == 0:
        return samples
    win = max(1, int(sr * 0.01))  # 10 ms frame
    thresh = 10.0 ** (thresh_db / 20.0)
    n_frames = (samples.size + win - 1) // win
    padded = np.pad(samples, (0, n_frames * win - samples.size))
    rms = np.sqrt(np.mean(padded.reshape(n_frames, win) ** 2, axis=1))
    idx = np.where(rms > thresh)[0]
    if idx.size == 0:
        return samples
    pad = int(sr * pad_ms / 1000.0)
    start = max(0, int(idx[0] * win) - pad)
    end = min(samples.size, int((idx[-1] + 1) * win) + pad)
    return apply_fade(samples[start:end], 10.0, 16.0, sr)


def run_ffmpeg(args: List[str]) -> None:
    ffmpeg = require_ffmpeg()
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"] + args
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg gagal: {' '.join(cmd)}\nSTDERR: {proc.stderr}")


def _make_communicate(text: str, voice: str, rate: str, pitch: str):
    sig = inspect.signature(edge_tts.Communicate.__init__)
    kwargs = {"voice": voice, "rate": rate, "pitch": pitch}
    if "boundary" in sig.parameters:
        kwargs["boundary"] = "WordBoundary"
    return edge_tts.Communicate(text, **kwargs)


async def synth_edge_tts(text: str, voice: str, rate: str, pitch: str, out_mp3: Path) -> List[Dict]:
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    last_err = None
    attempts = [
        (rate, pitch),
        (rate, "+0Hz"),
        ("+0%", "+0Hz"),
    ]
    for i, (r_val, p_val) in enumerate(attempts):
        for retry in range(2):
            try:
                comm = _make_communicate(text, voice, r_val, p_val)
                audio_bytes = bytearray()
                word_events = []
                async for chunk in comm.stream():
                    ctype = chunk.get("type")
                    if ctype == "audio":
                        audio_bytes.extend(chunk["data"])
                    elif ctype == "WordBoundary":
                        offset_ms = float(chunk.get("offset", 0)) / 10000.0
                        dur_ms = float(chunk.get("duration", 0)) / 10000.0
                        wtxt = str(chunk.get("text", "")).strip()
                        if wtxt:
                            word_events.append({
                                "text": wtxt,
                                "start_ms": offset_ms,
                                "end_ms": offset_ms + max(dur_ms, 40.0),
                            })
                if len(audio_bytes) < 512:
                    raise RuntimeError("Output audio edge-tts terlalu kecil / kosong.")
                out_mp3.write_bytes(bytes(audio_bytes))
                return word_events
            except Exception as err:
                last_err = err
                await asyncio.sleep(0.8 * (retry + 1 + i))
    raise RuntimeError(f"edge-tts gagal setelah beberapa percobaan untuk '{text[:40]}...': {last_err}")


def distribute_word_timings(display_text: str, duration_ms: float, raw_events: List[Dict]) -> List[Dict]:
    words = display_text.split()
    if not words:
        return []
    # If edge-tts returned sensible WordBoundary events, normalize their span to trimmed segment duration
    if raw_events and len(raw_events) >= max(1, int(0.6 * len(words))):
        raw_start = raw_events[0]["start_ms"]
        raw_end = max(raw_events[-1]["end_ms"], raw_start + 1.0)
        raw_span = raw_end - raw_start
        # Map display words proportionally onto raw timeline span scaled to trimmed duration_ms
        if len(raw_events) == len(words):
            out = []
            for w, ev in zip(words, raw_events):
                s = ((ev["start_ms"] - raw_start) / raw_span) * duration_ms
                e = ((ev["end_ms"] - raw_start) / raw_span) * duration_ms
                s = max(0.0, min(duration_ms, s))
                e = max(s + 20.0, min(duration_ms, e))
                out.append({"text": w, "start_ms": round(s, 1), "end_ms": round(e, 1)})
            return out

    # Robust weighted fallback based on character length + punctuation pause weights
    weights = []
    for w in words:
        base = max(2.0, float(len(w.strip(".,!?;:-'\"—"))))
        if w.endswith((".", "!", "?")):
            base += 3.0
        elif w.endswith((",", ";", ":", "...")):
            base += 1.6
        elif "—" in w:
            base += 1.4
        weights.append(base)
    total_w = sum(weights) or 1.0
    out = []
    cur = 0.0
    for w, wt in zip(words, weights):
        seg = (wt / total_w) * duration_ms
        out.append({"text": w, "start_ms": round(cur, 1), "end_ms": round(cur + seg, 1)})
        cur += seg
    if out:
        out[-1]["end_ms"] = round(duration_ms, 1)
    return out


# ---------------- PROCEDURAL SFX ---------------- #

def _rng(seed: int = 42) -> np.random.Generator:
    return np.random.default_rng(seed)


def _env_ad(n: int, attack_ms: float = 8.0, decay_curve: float = 3.5, sr: int = SR) -> np.ndarray:
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    a_n = max(1, int(sr * attack_ms / 1000.0))
    env = np.exp(-decay_curve * t)
    if a_n < n:
        env[:a_n] *= np.linspace(0.0, 1.0, a_n, dtype=np.float32)
    return env


def _lp_smooth(x: np.ndarray, alpha: float = 0.12) -> np.ndarray:
    out = np.empty_like(x)
    acc = 0.0
    for i in range(x.size):
        acc += alpha * (float(x[i]) - acc)
        out[i] = acc
    return out


def make_sfx(name: str, sr: int = SR) -> np.ndarray:
    raw = _make_sfx_raw(name, sr)
    if raw.size == 0:
        return raw
    pk = float(np.max(np.abs(raw)))
    if pk > 0.85:
        raw = raw * (0.85 / pk)
    return raw.astype(np.float32)


def _make_sfx_raw(name: str, sr: int = SR) -> np.ndarray:
    r = _rng(abs(hash(name)) % (2 ** 31))

    if name == "chime_soft":
        dur = 0.55
        t = np.arange(int(sr * dur), dtype=np.float32) / sr
        y = 0.45 * np.sin(2 * np.pi * 659.25 * t) * np.exp(-5.0 * t)
        y += 0.35 * np.sin(2 * np.pi * 987.77 * t) * np.exp(-6.0 * t)
        y += 0.25 * np.sin(2 * np.pi * 1318.5 * t) * np.exp(-7.5 * t)
        return apply_fade(y, 8, 60, sr)

    if name == "bubble_pop":
        dur = 0.16
        t = np.arange(int(sr * dur), dtype=np.float32) / sr
        freq = 280.0 + 920.0 * (t / dur) ** 0.7
        phase = 2 * np.pi * np.cumsum(freq) / sr
        return apply_fade(0.75 * np.sin(phase) * _env_ad(t.size, 4, 4.5, sr), 3, 20, sr)

    if name == "phone_buzz":
        dur = 0.92
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / sr
        y = np.zeros(n, dtype=np.float32)
        for start, stop in [(0.02, 0.34), (0.46, 0.78)]:
            m = (t >= start) & (t <= stop)
            tt = t[m] - start
            sig = 0.5 * np.sin(2 * np.pi * 155 * tt) + 0.35 * np.sin(2 * np.pi * 310 * tt)
            mod = 0.65 + 0.35 * np.sin(2 * np.pi * 24 * tt)
            y[m] = sig * mod
        return apply_fade(y * 0.65, 10, 30, sr)

    if name == "phone_click":
        dur = 0.08
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / sr
        y = 0.6 * np.sin(2 * np.pi * 1200 * t) * np.exp(-55 * t)
        y += 0.25 * r.normal(0, 1, n).astype(np.float32) * np.exp(-75 * t)
        return apply_fade(y, 1, 10, sr)

    if name == "rustle":
        dur = 0.36
        n = int(sr * dur)
        noise = r.normal(0, 1, n).astype(np.float32)
        # simple band emphasis via diff minus smoothed
        crinkle = np.diff(noise, prepend=0.0)
        crinkle = _lp_smooth(crinkle, 0.35)
        t = np.linspace(0, 1, n, dtype=np.float32)
        env = np.maximum(0.0, np.sin(np.pi * t)) ** 1.1 * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * t))
        return apply_fade(crinkle * env * 1.4, 8, 25, sr)

    if name == "whoosh_soft":
        dur = 0.34
        n = int(sr * dur)
        noise = r.normal(0, 1, n).astype(np.float32)
        sm = _lp_smooth(noise, 0.09)
        t = np.linspace(0, 1, n, dtype=np.float32)
        env = np.maximum(0.0, np.sin(np.pi * t)) ** 1.6
        return apply_fade(sm * env * 2.2, 10, 30, sr)

    if name == "whoosh_cast":
        dur = 0.42
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / sr
        noise = _lp_smooth(r.normal(0, 1, n).astype(np.float32), 0.16)
        env = np.maximum(0.0, np.sin(np.pi * t / dur)) ** 1.4
        whistle = 0.22 * np.sin(2 * np.pi * np.cumsum(420 + 950 * np.sin(np.pi * t / dur)) / sr)
        return apply_fade((noise * 1.8 + whistle) * env, 8, 25, sr)

    if name == "plop":
        dur = 0.32
        t = np.arange(int(sr * dur), dtype=np.float32) / sr
        # Drop down then bubble bounce up!
        freq = 210.0 * np.exp(-4.0 * t) + 190.0 * np.sin(np.pi * np.clip(t / 0.16, 0, 1))
        phase = 2 * np.pi * np.cumsum(np.maximum(80.0, freq)) / sr
        y = 0.72 * np.sin(phase) * np.exp(-9.5 * t)
        splash = _lp_smooth(r.normal(0, 1, t.size).astype(np.float32), 0.18) * np.exp(-14.0 * t) * 0.55
        return apply_fade(y + splash, 3, 25, sr)

    if name == "splash_small":
        dur = 0.48
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / sr
        noise = _lp_smooth(r.normal(0, 1, n).astype(np.float32), 0.22)
        env = np.exp(-5.8 * t) * (1.0 - np.exp(-80.0 * t))
        return apply_fade(noise * env * 1.8, 4, 40, sr)

    if name == "splash_big":
        dur = 0.72
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / sr
        noise = _lp_smooth(r.normal(0, 1, n).astype(np.float32), 0.15)
        env = np.exp(-3.6 * t) * (1.0 - np.exp(-55.0 * t))
        thump = 0.45 * np.sin(2 * np.pi * (120 * np.exp(-4 * t) + 45) * t) * np.exp(-7 * t)
        return apply_fade(noise * env * 2.1 + thump, 5, 60, sr)

    if name == "laptop_close":
        dur = 0.18
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / sr
        y = 0.7 * np.sin(2 * np.pi * 240 * t) * np.exp(-32 * t)
        click = 0.55 * r.normal(0, 1, n).astype(np.float32) * np.exp(-90 * t)
        return apply_fade(y + click, 1, 15, sr)

    if name == "tension_twang":
        dur = 0.52
        t = np.arange(int(sr * dur), dtype=np.float32) / sr
        freq = 180.0 + 260.0 * (t / dur) ** 0.6 + 18 * np.sin(2 * np.pi * 22 * t)
        phase = 2 * np.pi * np.cumsum(freq) / sr
        y = (0.55 * np.sin(phase) + 0.25 * np.sin(2 * phase)) * _env_ad(t.size, 8, 3.2, sr)
        return apply_fade(y, 5, 40, sr)

    if name == "poof_mist":
        dur = 0.68
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / sr
        noise = _lp_smooth(r.normal(0, 1, n).astype(np.float32), 0.10)
        low = 0.26 * np.sin(2 * np.pi * (95 - 35 * t) * t) * np.exp(-5.0 * t)
        env = np.maximum(0.0, np.sin(np.pi * np.clip(t / dur, 0, 1))) ** 0.85 * np.exp(-1.5 * t)
        return apply_fade(noise * env * 2.2 + low, 6, 80, sr)

    if name == "cat_meow":
        dur = 0.44
        t = np.arange(int(sr * dur), dtype=np.float32) / sr
        u = t / dur
        freq = 540.0 + 240.0 * np.sin(np.pi * u) - 180.0 * (u ** 2)
        phase = 2 * np.pi * np.cumsum(freq) / sr
        y = 0.45 * np.sin(phase) + 0.22 * np.sin(2 * phase) + 0.10 * np.sin(3 * phase)
        env = np.maximum(0.0, np.sin(np.pi * u)) ** 0.9
        return apply_fade(y * env * 0.72, 12, 30, sr)

    if name == "pop_comic":
        dur = 0.24
        t = np.arange(int(sr * dur), dtype=np.float32) / sr
        freq = 320.0 + 520.0 * np.exp(-14 * t)
        y = 0.75 * np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-14 * t)
        y += 0.35 * np.sin(2 * np.pi * 880 * t) * np.exp(-18 * t)
        return apply_fade(y, 2, 20, sr)

    if name == "stamp_thud":
        dur = 0.26
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / sr
        body = 0.80 * np.sin(2 * np.pi * (145 * np.exp(-8 * t) + 52) * t) * np.exp(-15 * t)
        slap = 0.38 * _lp_smooth(r.normal(0, 1, n).astype(np.float32), 0.35) * np.exp(-50 * t)
        return apply_fade(body + slap, 2, 25, sr)

    if name == "sniff":
        dur = 0.22
        n = int(sr * dur)
        t = np.linspace(0, 1, n, dtype=np.float32)
        noise = np.diff(r.normal(0, 1, n).astype(np.float32), prepend=0.0)
        noise = _lp_smooth(noise, 0.26)
        env = np.maximum(0.0, np.sin(np.pi * t)) ** 1.3
        return apply_fade(noise * env * 1.1, 8, 20, sr)

    if name == "table_tap":
        dur = 0.18
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / sr
        y = 0.72 * np.sin(2 * np.pi * 175 * t) * np.exp(-28 * t)
        y += 0.28 * np.sin(2 * np.pi * 420 * t) * np.exp(-42 * t)
        return apply_fade(y, 1, 18, sr)

    if name == "eureka_ding":
        dur = 0.90
        t = np.arange(int(sr * dur), dtype=np.float32) / sr
        y = 0.45 * np.sin(2 * np.pi * 1046.5 * t) * np.exp(-3.6 * t)
        y += 0.32 * np.sin(2 * np.pi * 1318.5 * t) * np.exp(-4.2 * t)
        y += 0.26 * np.sin(2 * np.pi * 1568.0 * t) * np.exp(-5.0 * t)
        y += 0.18 * np.sin(2 * np.pi * 2093.0 * t) * np.exp(-6.5 * t)
        return apply_fade(y * 0.8, 5, 100, sr)

    if name == "door_open":
        dur = 0.42
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / sr
        knock = 0.35 * np.sin(2 * np.pi * 190 * t) * np.exp(-24 * t)
        creak = 0.12 * np.sin(2 * np.pi * np.cumsum(380 + 85 * np.sin(2 * np.pi * 3.5 * t)) / sr)
        creak *= np.sin(np.pi * np.clip(t / dur, 0, 1))
        return apply_fade(knock + creak, 6, 40, sr)

    raise KeyError(f"SFX tidak dikenal: {name}")


# ---------------- PROCEDURAL BGM ---------------- #

def _pluck(freq: float, dur_s: float, sr: int = SR) -> np.ndarray:
    n = int(sr * dur_s)
    t = np.arange(n, dtype=np.float32) / sr
    # Warm wooden marimba/kalimba tone
    y = (
        0.66 * np.sin(2 * np.pi * freq * t) * np.exp(-6.2 * t)
        + 0.22 * np.sin(2 * np.pi * (2.0 * freq) * t) * np.exp(-11.5 * t)
        + 0.10 * np.sin(2 * np.pi * (3.0 * freq) * t) * np.exp(-18.0 * t)
    )
    a = min(int(sr * 0.006), n // 3)
    if a > 1:
        y[:a] *= np.linspace(0.0, 1.0, a, dtype=np.float32)
    return y


def make_bgm(total_samples: int, segments: List[Dict], sr: int = SR) -> np.ndarray:
    bgm = np.zeros(total_samples, dtype=np.float32)
    beat_s = 60.0 / 112.0  # cheerful, relaxed Indonesian comedy storytelling groove
    bar_s = beat_s * 4.0

    # Warm C-Am-F-G progression (calm daytime feel, never chaotic/loud)
    chords = [
        [261.63, 329.63, 392.00, 523.25],  # C
        [220.00, 261.63, 329.63, 440.00],  # Am
        [174.61, 220.00, 261.63, 349.23],  # F
        [196.00, 246.94, 293.66, 392.00],  # G
    ]
    bass_notes = [130.81, 110.00, 87.31, 98.00]
    melody_pattern = [
        (0.0, 0), (0.5, 2), (1.0, 1), (1.5, 3),
        (2.0, 2), (3.0, 1), (3.5, 0),
    ]

    total_dur_s = total_samples / sr
    n_bars = int(math.ceil(total_dur_s / bar_s))
    r = _rng(2026)

    for b in range(n_bars):
        ci = b % len(chords)
        chord = chords[ci]
        bass = bass_notes[ci]
        bar_t0 = b * bar_s

        # Soft bass pulse on beat 0 & 2
        for bt in (0.0, 2.0):
            idx = int((bar_t0 + bt * beat_s) * sr)
            if idx < total_samples:
                p = _pluck(bass, beat_s * 1.6, sr) * 0.28
                end = min(total_samples, idx + p.size)
                bgm[idx:end] += p[:end - idx]

        # Warm marimba pattern
        for bt, n_idx in melody_pattern:
            idx = int((bar_t0 + bt * beat_s) * sr)
            if idx < total_samples:
                oct_mul = 1.0 if (b % 4 != 3 or bt < 2.0) else 2.0
                p = _pluck(chord[n_idx] * oct_mul, beat_s * 0.9, sr) * 0.16
                end = min(total_samples, idx + p.size)
                bgm[idx:end] += p[:end - idx]

        # Subtle gentle shaker on off-beats
        for bt in (0.5, 1.5, 2.5, 3.5):
            idx = int((bar_t0 + bt * beat_s) * sr)
            sh_n = int(sr * 0.045)
            if idx + sh_n < total_samples:
                sh = np.diff(r.normal(0, 1, sh_n).astype(np.float32), prepend=0.0)
                sh *= np.exp(-np.linspace(0, 8, sh_n, dtype=np.float32)) * 0.025
                bgm[idx:idx + sh_n] += sh

    # Soft global lowpass warmth so BGM never clashes with voice clarity
    # (fast vectorized 1st-order smoothing via moving average kernel)
    kernel = np.array([0.2, 0.3, 0.3, 0.2], dtype=np.float32)
    bgm = np.convolve(bgm, kernel, mode="same")

    # Dynamic speech ducking + hard mute comedy beats
    env = np.full(total_samples, 0.42, dtype=np.float32)
    for seg in segments:
        s0 = max(0, int(seg["start_ms"] * sr / 1000.0))
        s1 = min(total_samples, int(seg["end_ms"] * sr / 1000.0))
        env[s0:s1] = 0.20  # gentle duck while character speaks
        if seg.get("mute_bgm_after"):
            m0 = s1
            m1 = min(total_samples, int((seg["end_ms"] + seg.get("pause_after_ms", 500)) * sr / 1000.0))
            env[m0:m1] = 0.0

    # Smooth ducking transitions (~65ms window)
    win = int(sr * 0.065)
    if win > 1:
        box = np.hanning(win).astype(np.float32)
        box /= box.sum()
        # Downsample envelope smoothing for speed
        step = 240
        env_ds = env[::step]
        box_ds = np.hanning(max(5, win // step)).astype(np.float32)
        box_ds /= box_ds.sum()
        env_ds = np.convolve(env_ds, box_ds, mode="same")
        env = np.interp(np.arange(total_samples), np.arange(env_ds.size) * step, env_ds).astype(np.float32)

    # Smooth fade in / out on music bed
    bgm = bgm * env
    fi = min(int(sr * 0.45), total_samples // 6)
    fo = min(int(sr * 1.4), total_samples // 4)
    if fi > 1:
        bgm[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 1:
        bgm[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return bgm * 0.72


# ---------------- VOICE LAYER BUILDER ---------------- #

async def build_segment_voice(seg: Dict, voices_cfg: Dict) -> Tuple[np.ndarray, List[Dict]]:
    speaker = seg["speaker"]
    vcfg = voices_cfg["voices"][speaker]
    text_for_tts = seg.get("tts_text") or seg["text"]
    base_rate = seg.get("rate_override") or vcfg["rate"]
    base_pitch = seg.get("pitch_override") or vcfg["pitch"]
    mode = seg.get("voice_mode")
    mode_filter = vcfg.get("modes", {}).get(mode) if mode else None

    layers = vcfg["layers"]
    rendered_layers = []
    primary_events = []

    for li, layer in enumerate(layers):
        l_voice = layer.get("tts_voice") or vcfg["tts_voice"]
        raw_mp3 = TMP_AUDIO / f"{seg['id']}_l{li}_raw.mp3"
        proc_wav = TMP_AUDIO / f"{seg['id']}_l{li}_proc.wav"

        # Slightly vary rate on chorus layers so crowd feels natural
        l_rate = base_rate
        l_pitch = base_pitch
        if li > 0:
            # shift slightly for chorus separation
            l_pitch = f"{int(base_pitch.replace('Hz', '')) + (4 if li == 1 else -3):+d}Hz"

        events = await synth_edge_tts(text_for_tts, l_voice, l_rate, l_pitch, raw_mp3)
        if li == 0:
            primary_events = events

        fchain = layer["filter"]
        if mode_filter:
            fchain = f"{fchain},{mode_filter}"

        run_ffmpeg([
            "-i", str(raw_mp3),
            "-af", fchain,
            "-ac", "1",
            "-ar", str(SR),
            "-sample_fmt", "s16",
            str(proc_wav),
        ])
        samples, _ = read_wav_mono(proc_wav)
        samples = trim_silence_np(samples, SR)
        delay_samples = int(SR * float(layer.get("delay_ms", 0)) / 1000.0)
        gain = float(layer.get("gain", 1.0))
        rendered_layers.append((samples * gain, delay_samples))

    # Mix all layers cleanly
    max_len = max((d + s.size) for s, d in rendered_layers)
    mixed = np.zeros(max_len, dtype=np.float32)
    for s, d in rendered_layers:
        mixed[d:d + s.size] += s

    mixed = rms_normalize(mixed, target_dbfs=voices_cfg.get("target_rms_dbfs", -18.5))
    return mixed, primary_events


def compute_energy_envelope(samples: np.ndarray, sr: int = SR, fps: int = 60) -> List[float]:
    hop = max(1, sr // fps)
    n_frames = (samples.size + hop - 1) // hop
    env = []
    for i in range(n_frames):
        seg = samples[i * hop:(i + 1) * hop]
        rms = float(np.sqrt(np.mean(seg ** 2))) if seg.size else 0.0
        # Map cleanly to 0..1 visual lip-sync openness
        val = min(1.0, max(0.0, (rms - 0.015) / 0.145))
        env.append(round(val, 3))
    return env


async def build_all_audio() -> Dict:
    require_ffmpeg()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if TMP_AUDIO.exists():
        shutil.rmtree(TMP_AUDIO)
    TMP_AUDIO.mkdir(parents=True, exist_ok=True)

    script = json.loads(CONFIG_SCRIPT.read_text(encoding="utf-8"))
    voices_cfg = json.loads(CONFIG_VOICES.read_text(encoding="utf-8"))

    segments_meta = []
    voice_chunks = []
    cursor_ms = float(script.get("intro_lead_ms", 350))

    print(f"[audio] Merender {len(script['segments'])} segmen suara untuk 7 karakter...")
    for idx, seg in enumerate(script["segments"], start=1):
        pause_before = float(seg.get("pause_before_ms", 100))
        pause_after = float(seg.get("pause_after_ms", 200))
        cursor_ms += pause_before

        audio_np, raw_events = await build_segment_voice(seg, voices_cfg)
        dur_ms = (audio_np.size / SR) * 1000.0
        start_ms = cursor_ms
        end_ms = start_ms + dur_ms

        word_timings = distribute_word_timings(seg["text"], dur_ms, raw_events)
        abs_sfx = []
        for sfx in seg.get("sfx", []):
            if sfx.get("anchor") == "end":
                rel_ms = dur_ms + float(sfx.get("offset_ms", 0))
            elif "at_pct" in sfx:
                rel_ms = dur_ms * float(sfx["at_pct"]) + float(sfx.get("offset_ms", 0))
            else:
                rel_ms = float(sfx.get("at_ms", 0))
            rel_ms = max(0.0, min(dur_ms + pause_after * 0.85, rel_ms))
            abs_sfx.append({
                "name": sfx["name"],
                "at_ms": round(start_ms + rel_ms, 1),
                "gain": float(sfx.get("gain", 0.35)),
            })

        vcfg = voices_cfg["voices"][seg["speaker"]]
        seg_meta = {
            "id": seg["id"],
            "scene": seg["scene"],
            "shot": seg["shot"],
            "speaker": seg["speaker"],
            "speaker_label": vcfg["label"],
            "badge_bg": vcfg["badge_bg"],
            "badge_fg": vcfg["badge_fg"],
            "text": seg["text"],
            "start_ms": round(start_ms, 1),
            "end_ms": round(end_ms, 1),
            "duration_ms": round(dur_ms, 1),
            "pause_after_ms": pause_after,
            "transition_in": seg.get("transition_in"),
            "expression": seg.get("expression"),
            "mute_bgm_after": bool(seg.get("mute_bgm_after", False)),
            "word_timings": word_timings,
            "sfx": abs_sfx,
        }
        segments_meta.append(seg_meta)
        voice_chunks.append((int(start_ms * SR / 1000.0), audio_np))
        print(f"  [{idx:02d}/{len(script['segments'])}] {seg['id']} ({seg['speaker']:14s}) {dur_ms/1000:.2f}s -> {seg['text'][:42]}...")
        cursor_ms = end_ms + pause_after

    total_ms = cursor_ms + float(script.get("outro_hold_ms", 2600))
    total_samples = int(math.ceil(total_ms * SR / 1000.0))

    # Place voice tracks sequentially (guaranteed zero collision!)
    voice_bus = np.zeros(total_samples, dtype=np.float32)
    for start_idx, chunk in voice_chunks:
        end_idx = min(total_samples, start_idx + chunk.size)
        voice_bus[start_idx:end_idx] += chunk[:end_idx - start_idx]

    # Render SFX bus
    sfx_cache: Dict[str, np.ndarray] = {}
    sfx_bus = np.zeros(total_samples, dtype=np.float32)
    for seg in segments_meta:
        for sfx in seg["sfx"]:
            name = sfx["name"]
            if name not in sfx_cache:
                sfx_cache[name] = make_sfx(name, SR)
            clip = sfx_cache[name] * sfx["gain"]
            idx = max(0, int(sfx["at_ms"] * SR / 1000.0))
            end = min(total_samples, idx + clip.size)
            if end > idx:
                sfx_bus[idx:end] += clip[:end - idx]

    # Render gentle ducked BGM
    print("[audio] Meracik musik latar prosedural + auto-ducking + SFX...")
    bgm_bus = make_bgm(total_samples, segments_meta, SR)

    # Final master mix with ceiling safety
    master = voice_bus * 1.0 + bgm_bus * 0.90 + sfx_bus * 0.78
    master = soft_limit(master, limit_db=voices_cfg.get("master_peak_limit_db", -1.5))

    master_wav = OUTPUT_DIR / "master_audio.wav"
    write_wav_mono(master_wav, master, SR)

    # Compute lip-sync envelope strictly from voice_bus (so BGM never moves mouths!)
    env_fps = 60
    envelope = compute_energy_envelope(voice_bus, SR, env_fps)

    # Compute scene ranges
    scenes = []
    for seg in segments_meta:
        if not scenes or scenes[-1]["scene"] != seg["scene"]:
            s_start = 0.0 if not scenes else (seg["start_ms"] - 220.0)
            scenes.append({
                "scene": seg["scene"],
                "start_ms": round(max(0.0, s_start), 1),
                "end_ms": round(seg["end_ms"] + seg["pause_after_ms"], 1),
                "transition_in": seg.get("transition_in") or "fade",
            })
        else:
            scenes[-1]["end_ms"] = round(seg["end_ms"] + seg["pause_after_ms"], 1)

    outro_start = round(cursor_ms, 1)
    timeline = {
        "title": script["title"],
        "handle": script["handle"],
        "credit": script["credit"],
        "logical_width": script["logical_width"],
        "logical_height": script["logical_height"],
        "fps": script["fps"],
        "sample_rate": SR,
        "total_ms": round(total_ms, 1),
        "outro_start_ms": outro_start,
        "envelope_fps": env_fps,
        "envelope": envelope,
        "scenes": scenes,
        "segments": segments_meta,
    }

    timeline_path = OUTPUT_DIR / "timeline.json"
    timeline_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")

    # Cleanup temp mp3/wav
    shutil.rmtree(TMP_AUDIO, ignore_errors=True)
    peak_db = 20.0 * math.log10(max(1e-6, float(np.max(np.abs(master)))))
    print(f"[audio] Selesai! Durasi total: {total_ms/1000:.2f}s | Peak: {peak_db:.2f} dBFS | File: {master_wav}")
    return timeline


def main():
    asyncio.run(build_all_audio())


if __name__ == "__main__":
    main()
