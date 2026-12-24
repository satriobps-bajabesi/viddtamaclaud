"""Procedural SFX & BGM generator using pure NumPy (zero external MP3 deps)."""

from __future__ import annotations
import numpy as np


def _env_ad(n: int, attack_frac: float = 0.05, decay_pow: float = 2.0) -> np.ndarray:
    if n <= 0:
        return np.zeros(0, dtype=np.float32)
    a = max(1, int(n * attack_frac))
    out = np.ones(n, dtype=np.float32)
    out[:a] = np.linspace(0.0, 1.0, a, dtype=np.float32)
    rem = n - a
    if rem > 0:
        out[a:] = np.linspace(1.0, 0.0, rem, dtype=np.float32) ** decay_pow
    return out


def _normalize(x: np.ndarray, peak: float = 0.85) -> np.ndarray:
    m = float(np.max(np.abs(x))) if x.size else 0.0
    if m < 1e-6:
        return x.astype(np.float32)
    return (x * (peak / m)).astype(np.float32)


def _moving_avg(x: np.ndarray, win: int) -> np.ndarray:
    if win <= 1 or x.size == 0:
        return x.astype(np.float32)
    kernel = np.ones(win, dtype=np.float32) / float(win)
    return np.convolve(x, kernel, mode="same").astype(np.float32)


def _simple_bandpass(noise: np.ndarray, sr: int, low_hz: float, high_hz: float) -> np.ndarray:
    win_hi = max(1, int(sr / max(high_hz, 50.0) * 0.5))
    win_lo = max(1, int(sr / max(low_hz, 20.0) * 0.5))
    lp = _moving_avg(noise, win_hi)
    sub = _moving_avg(lp, win_lo)
    return (lp - sub).astype(np.float32)


def generate_sfx(name: str, sr: int = 44100) -> np.ndarray:
    """Generate a single mono float32 SFX array."""
    rng = np.random.default_rng(abs(hash(name)) % (2**32))

    if name == "whoosh":
        n = int(0.32 * sr)
        t = np.linspace(0, 0.32, n, endpoint=False, dtype=np.float32)
        noise = rng.standard_normal(n).astype(np.float32)
        bp = _simple_bandpass(noise, sr, 280.0, 2200.0)
        sweep = np.sin(np.pi * (t / 0.32)) ** 1.6
        return _normalize(bp * sweep, 0.72)

    if name == "pop":
        n = int(0.11 * sr)
        t = np.linspace(0, 0.11, n, endpoint=False, dtype=np.float32)
        freq = np.linspace(540.0, 180.0, n, dtype=np.float32)
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        return _normalize(np.sin(phase) * _env_ad(n, 0.08, 2.2), 0.75)

    if name == "notif_ping":
        n = int(0.48 * sr)
        t = np.linspace(0, 0.48, n, endpoint=False, dtype=np.float32)
        out = np.zeros(n, dtype=np.float32)
        for start, f in [(0.0, 987.77), (0.14, 1318.51)]:
            s = int(start * sr)
            ln = n - s
            tt = np.linspace(0, ln / sr, ln, endpoint=False, dtype=np.float32)
            tone = np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * 2 * f * tt)
            out[s:] += tone * _env_ad(ln, 0.02, 3.0)
        return _normalize(out, 0.78)

    if name == "drill_whir":
        n = int(1.05 * sr)
        t = np.linspace(0, 1.05, n, endpoint=False, dtype=np.float32)
        rpm = 110.0 + 185.0 * np.sin(np.pi * (t / 1.05)) ** 0.7
        phase = 2.0 * np.pi * np.cumsum(rpm) / sr
        buzz = 0.55 * np.sin(phase) + 0.35 * np.sin(2 * phase) + 0.2 * np.sin(3.01 * phase)
        buzz += 0.12 * _simple_bandpass(rng.standard_normal(n).astype(np.float32), sr, 900, 3400)
        trem = 0.8 + 0.2 * np.sin(2 * np.pi * 28.0 * t)
        return _normalize(buzz * trem * _env_ad(n, 0.08, 1.4), 0.65)

    if name == "coffee_swirl":
        n = int(0.95 * sr)
        t = np.linspace(0, 0.95, n, endpoint=False, dtype=np.float32)
        noise = _simple_bandpass(rng.standard_normal(n).astype(np.float32), sr, 420, 1600)
        mod = 0.4 + 0.6 * (0.5 + 0.5 * np.sin(2 * np.pi * 5.2 * t))
        return _normalize(noise * mod * _env_ad(n, 0.1, 1.5), 0.5)

    if name == "paper_rustle":
        n = int(0.45 * sr)
        noise = _simple_bandpass(rng.standard_normal(n).astype(np.float32), sr, 1800, 6200)
        t = np.linspace(0, 0.45, n, endpoint=False, dtype=np.float32)
        gate = (np.sin(2 * np.pi * 17.0 * t) * np.cos(2 * np.pi * 9.0 * t)) ** 2
        return _normalize(noise * (0.25 + gate) * _env_ad(n, 0.08, 1.6), 0.6)

    if name == "water_splash":
        n = int(0.85 * sr)
        noise = rng.standard_normal(n).astype(np.float32)
        low = _simple_bandpass(noise, sr, 140, 850)
        hi = _simple_bandpass(noise, sr, 1100, 5200)
        t = np.linspace(0, 0.85, n, endpoint=False, dtype=np.float32)
        out = low * _env_ad(n, 0.03, 1.9) + 0.75 * hi * _env_ad(n, 0.05, 2.7)
        for off, f0 in [(0.12, 340), (0.22, 480), (0.36, 410), (0.5, 560)]:
            s = int(off * sr)
            ln = min(int(0.08 * sr), n - s)
            if ln > 0:
                tt = np.linspace(0, ln / sr, ln, endpoint=False, dtype=np.float32)
                f = np.linspace(f0, f0 * 1.9, ln, dtype=np.float32)
                out[s:s + ln] += 0.25 * np.sin(2 * np.pi * np.cumsum(f) / sr) * _env_ad(ln, 0.1, 2.0)
        return _normalize(out, 0.82)

    if name == "reel_drag":
        n = int(1.25 * sr)
        out = np.zeros(n, dtype=np.float32)
        rate = 24.0
        pos = 0.0
        while pos < 1.2:
            idx = int(pos * sr)
            ln = min(int(0.018 * sr), n - idx)
            if ln > 0:
                tt = np.linspace(0, ln / sr, ln, endpoint=False, dtype=np.float32)
                click = np.sin(2 * np.pi * 2400 * tt) + 0.5 * np.sin(2 * np.pi * 3850 * tt)
                out[idx:idx + ln] += click * _env_ad(ln, 0.04, 3.0)
            rate = min(46.0, rate + 0.9)
            pos += 1.0 / rate
        return _normalize(out, 0.75)

    if name == "stamp_thud":
        n = int(0.38 * sr)
        t = np.linspace(0, 0.38, n, endpoint=False, dtype=np.float32)
        freq = 165.0 * np.exp(-t * 14.0) + 42.0
        thump = np.sin(2 * np.pi * np.cumsum(freq) / sr) * _env_ad(n, 0.01, 3.2)
        smack = _simple_bandpass(rng.standard_normal(n).astype(np.float32), sr, 600, 2900) * _env_ad(n, 0.01, 6.0)
        return _normalize(thump + 0.65 * smack, 0.9)

    if name == "boing":
        n = int(0.55 * sr)
        t = np.linspace(0, 0.55, n, endpoint=False, dtype=np.float32)
        f = 220.0 + 180.0 * np.exp(-t * 3.5) * np.sin(2 * np.pi * 8.5 * t)
        return _normalize(np.sin(2 * np.pi * np.cumsum(f) / sr) * _env_ad(n, 0.02, 1.8), 0.72)

    if name == "drum_sting":
        # Ba-dum-tss comedy punctuation
        n = int(0.95 * sr)
        out = np.zeros(n, dtype=np.float32)
        for off, f0 in [(0.0, 150.0), (0.16, 110.0)]:
            s = int(off * sr)
            ln = min(int(0.22 * sr), n - s)
            tt = np.linspace(0, ln / sr, ln, endpoint=False, dtype=np.float32)
            f = f0 * np.exp(-tt * 9.0) + 48.0
            out[s:s + ln] += np.sin(2 * np.pi * np.cumsum(f) / sr) * _env_ad(ln, 0.02, 3.0)
        s = int(0.36 * sr)
        ln = n - s
        cym = _simple_bandpass(rng.standard_normal(ln).astype(np.float32), sr, 3200, 9500)
        out[s:] += 0.65 * cym * _env_ad(ln, 0.01, 2.4)
        return _normalize(out, 0.8)

    if name == "crowd_gasp":
        n = int(0.65 * sr)
        noise = rng.standard_normal(n).astype(np.float32)
        f1 = _simple_bandpass(noise, sr, 420, 1100)
        f2 = _simple_bandpass(noise, sr, 1300, 2600)
        return _normalize((f1 + 0.55 * f2) * _env_ad(n, 0.16, 1.8), 0.65)

    if name == "crowd_cheer":
        n = int(1.6 * sr)
        noise = rng.standard_normal(n).astype(np.float32)
        bed = _simple_bandpass(noise, sr, 400, 2800)
        t = np.linspace(0, 1.6, n, endpoint=False, dtype=np.float32)
        clap_env = 0.65 + 0.35 * np.abs(np.sin(2 * np.pi * 11.0 * t))
        return _normalize(bed * clap_env * _env_ad(n, 0.15, 1.3), 0.62)

    if name == "fanfare":
        notes = [(0.0, 523.25), (0.14, 659.25), (0.28, 783.99), (0.44, 1046.50)]
        n = int(1.25 * sr)
        out = np.zeros(n, dtype=np.float32)
        for off, f in notes:
            s = int(off * sr)
            ln = n - s
            tt = np.linspace(0, ln / sr, ln, endpoint=False, dtype=np.float32)
            tone = 0.65 * np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * 2 * f * tt)
            out[s:] += tone * _env_ad(ln, 0.03, 2.2)
        return _normalize(out, 0.72)

    # Fallback gentle click
    n = int(0.08 * sr)
    t = np.linspace(0, 0.08, n, endpoint=False, dtype=np.float32)
    return _normalize(np.sin(2 * np.pi * 440 * t) * _env_ad(n, 0.05, 2.5), 0.5)


def generate_bgm_loop(duration_sec: float, sr: int = 44100) -> np.ndarray:
    """Light, upbeat kampung-comedy marimba/bass loop (no copyright)."""
    total = max(1, int(duration_sec * sr))
    out = np.zeros(total, dtype=np.float32)
    bpm = 104.0
    beat = 60.0 / bpm  # ~0.577 s
    bass_prog = [130.81, 130.81, 146.83, 196.00, 164.81, 164.81, 146.83, 196.00]
    melody = [523.25, 0, 659.25, 587.33, 523.25, 0, 392.00, 440.00,
              523.25, 659.25, 783.99, 0, 659.25, 587.33, 523.25, 0]

    n_beats = int(duration_sec / beat) + 2
    for b in range(n_beats):
        start = int(b * beat * sr)
        if start >= total:
            break
        # Plucked bass every beat
        bf = bass_prog[b % len(bass_prog)]
        bln = min(int(0.32 * sr), total - start)
        tt = np.linspace(0, bln / sr, bln, endpoint=False, dtype=np.float32)
        out[start:start + bln] += 0.34 * np.sin(2 * np.pi * bf * tt) * _env_ad(bln, 0.04, 2.8)

        # Soft woodblock offbeat tick
        off = int((b + 0.5) * beat * sr)
        if off < total:
            tln = min(int(0.03 * sr), total - off)
            ttt = np.linspace(0, tln / sr, tln, endpoint=False, dtype=np.float32)
            out[off:off + tln] += 0.1 * np.sin(2 * np.pi * 1180 * ttt) * _env_ad(tln, 0.05, 4.0)

        # Light marimba melody (eighth notes)
        for sub in (0, 1):
            idx = (b * 2 + sub) % len(melody)
            mf = melody[idx]
            if mf <= 0:
                continue
            ms = int((b + sub * 0.5) * beat * sr)
            if ms >= total:
                continue
            mln = min(int(0.24 * sr), total - ms)
            mt = np.linspace(0, mln / sr, mln, endpoint=False, dtype=np.float32)
            pluck = np.sin(2 * np.pi * mf * mt) + 0.25 * np.sin(2 * np.pi * 3 * mf * mt)
            out[ms:ms + mln] += 0.16 * pluck * _env_ad(mln, 0.03, 3.6)

    # Fade in/out gently
    fi = min(int(0.4 * sr), total // 4)
    fo = min(int(0.8 * sr), total // 4)
    if fi > 0:
        out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 0:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return _normalize(out, 0.78)


def mix_audio_bed(
    voice_track: np.ndarray,
    sfx_events: list[dict],
    total_samples: int,
    sr: int = 44100,
    bgm_gain: float = 0.16,
    bgm_duck_gain: float = 0.045,
) -> np.ndarray:
    """Mix voice, ducked BGM, and scheduled SFX with soft limiter."""
    mix = np.zeros(total_samples, dtype=np.float32)

    # Sidechain envelope from voice energy
    v = np.zeros(total_samples, dtype=np.float32)
    v[:min(total_samples, voice_track.size)] = voice_track[:min(total_samples, voice_track.size)]
    win = max(1, int(0.09 * sr))
    env = _moving_avg(np.abs(v), win)
    speaking = np.clip((env - 0.015) / 0.06, 0.0, 1.0)
    speaking = _moving_avg(speaking, max(1, int(0.18 * sr)))
    duck_curve = bgm_gain * (1.0 - speaking) + bgm_duck_gain * speaking

    bgm = generate_bgm_loop(total_samples / float(sr), sr=sr)
    mix += bgm[:total_samples] * duck_curve

    # Add SFX
    cache: dict[str, np.ndarray] = {}
    for ev in sfx_events:
        name = ev["name"]
        gain = float(ev.get("gain", 0.35))
        t_sec = float(ev.get("time", 0.0))
        if name not in cache:
            cache[name] = generate_sfx(name, sr=sr)
        sfx = cache[name]
        s = max(0, int(round(t_sec * sr)))
        if s >= total_samples:
            continue
        e = min(total_samples, s + sfx.size)
        mix[s:e] += sfx[:e - s] * gain

    # Add voice cleanly on top
    mix += v

    # High-pass rumble trim (~65 Hz)
    rumble = _moving_avg(mix, max(1, int(sr / 65.0)))
    mix = mix - 0.55 * rumble

    # Soft limiter keeping peak <= 0.92
    peak = float(np.max(np.abs(mix))) if mix.size else 0.0
    if peak > 0.92:
        mix = np.tanh(mix * (1.0 / peak) * 1.15) * (0.92 / np.tanh(1.15))
    return mix.astype(np.float32)
