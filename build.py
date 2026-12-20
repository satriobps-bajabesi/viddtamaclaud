import asyncio
import glob
import json
import math
import os
import re
import subprocess
import tempfile
import textwrap
import wave
from pathlib import Path

import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

SAMPLE_RATE = 44100


# ============================================================
# UTILITAS TIMELINE & AUDIO
# ============================================================

def find_active_line(lines: list, t: float) -> dict:
    if t < lines[0]["start"]:
        return lines[0]
    for ln in lines:
        if ln["start"] <= t < ln["slot_end"]:
            return ln
    for ln in reversed(lines):
        if t >= ln["start"]:
            return ln
    return lines[0]


def read_wav_float(path: str) -> np.ndarray:
    with wave.open(path, "rb") as wf:
        ch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch == 1:
        data = np.stack([data, data], axis=1)
    else:
        data = data.reshape(-1, ch)[:, :2]
    return data


def write_wav_float(path: str, audio: np.ndarray) -> None:
    audio = np.clip(audio, -0.99, 0.99)
    pcm = (audio * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def to_stereo(x: np.ndarray) -> np.ndarray:
    if x.ndim == 1:
        return np.stack([x, x], axis=1).astype(np.float32)
    return x[:, :2].astype(np.float32)


def add_mix(dest: np.ndarray, src: np.ndarray, start_sec: float, gain: float = 1.0) -> None:
    src_st = to_stereo(src)
    start_idx = int(start_sec * SAMPLE_RATE)
    if start_idx >= dest.shape[0] or src_st.shape[0] == 0:
        return
    src_off = 0
    if start_idx < 0:
        src_off = -start_idx
        start_idx = 0
    avail = min(dest.shape[0] - start_idx, src_st.shape[0] - src_off)
    if avail <= 0:
        return
    dest[start_idx:start_idx + avail] += src_st[src_off:src_off + avail] * gain


def box_smooth(x: np.ndarray, win: int) -> np.ndarray:
    if win < 3 or x.shape[0] < win:
        return x.astype(np.float32)
    pad = win // 2
    xp = np.pad(x.astype(np.float32), (pad, win - 1 - pad), mode="edge")
    cs = np.concatenate(([0.0], np.cumsum(xp, dtype=np.float64)))
    return ((cs[win:] - cs[:-win]) / win).astype(np.float32)


def lp_smooth(x: np.ndarray, win: int) -> np.ndarray:
    if win < 3:
        return x.astype(np.float32)
    win = win if win % 2 == 1 else win + 1
    if win > 65:
        return box_smooth(box_smooth(x, win), max(3, win // 2))
    k = np.hanning(win).astype(np.float32)
    k /= np.sum(k) + 1e-8
    return np.convolve(x, k, mode="same").astype(np.float32)


def hp_simple(x: np.ndarray, win: int = 11) -> np.ndarray:
    return (x - lp_smooth(x, win)).astype(np.float32)


def add_reverb(sig: np.ndarray, wet: float = 0.28) -> np.ndarray:
    st = to_stereo(sig)
    out = st.copy()
    for delay_s, decay in [(0.085, 0.34), (0.17, 0.26), (0.29, 0.18), (0.43, 0.12)]:
        d = int(delay_s * SAMPLE_RATE)
        if d < out.shape[0]:
            out[d:, 0] += st[:-d, 0] * decay * wet
            out[d:, 1] += st[:-d, 1] * decay * wet * 0.9
    return out


# ============================================================
# GENERATOR SFX & MUSIK ORCHESTRAL TRAP CEO
# ============================================================

def sfx_whoosh(dur: float = 0.38) -> np.ndarray:
    rng = np.random.default_rng(101)
    n = int(dur * SAMPLE_RATE)
    t = np.linspace(0, dur, n, endpoint=False)
    noise = lp_smooth(rng.standard_normal(n).astype(np.float32), 15) - lp_smooth(rng.standard_normal(n).astype(np.float32), 95)
    env = np.sin(np.pi * t / dur) ** 1.6
    pan = np.linspace(0.25, 1.0, n)
    return np.stack([noise * env * (1.2 - pan * 0.5), noise * env * (0.4 + pan * 0.6)], axis=1) * 0.5


def sfx_bling(dur: float = 0.55) -> np.ndarray:
    n = int(dur * SAMPLE_RATE)
    t = np.linspace(0, dur, n, endpoint=False)
    sig = (
        np.sin(2 * np.pi * 2093.0 * t) * 0.5
        + np.sin(2 * np.pi * 3136.0 * t) * 0.35
        + np.sin(2 * np.pi * 4186.0 * t) * 0.25
    ) * np.exp(-6.5 * t)
    t2 = np.maximum(t - 0.08, 0.0)
    sig2 = np.sin(2 * np.pi * 2637.0 * t2) * np.exp(-7.5 * t2) * (t >= 0.08)
    return to_stereo((sig + 0.6 * sig2).astype(np.float32)) * 0.42


def sfx_bump(dur: float = 0.36) -> np.ndarray:
    n = int(dur * SAMPLE_RATE)
    t = np.linspace(0, dur, n, endpoint=False)
    freq = 180.0 + 260.0 * np.sin(2 * np.pi * 6.5 * t) * np.exp(-5.0 * t)
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    env = np.exp(-6.0 * t) * np.minimum(t / 0.015, 1.0)
    return to_stereo((np.sin(phase) * env).astype(np.float32)) * 0.5


def sfx_car_zoom(dur: float = 0.75) -> np.ndarray:
    rng = np.random.default_rng(202)
    n = int(dur * SAMPLE_RATE)
    t = np.linspace(0, dur, n, endpoint=False)
    freq = np.linspace(140.0, 72.0, n)
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    engine = np.tanh(2.5 * np.sin(phase) + 1.2 * np.sin(2 * phase)) * 0.3
    air = lp_smooth(rng.standard_normal(n).astype(np.float32), 21) * 0.25
    env = np.sin(np.pi * t / dur) ** 1.15
    return to_stereo(((engine + air) * env).astype(np.float32)) * 0.55


def sfx_bass_boom(dur: float = 1.65) -> np.ndarray:
    n = int(dur * SAMPLE_RATE)
    t = np.linspace(0, dur, n, endpoint=False)
    freq = 40.0 + 78.0 * np.exp(-4.5 * t)
    sub = np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE) * np.exp(-1.9 * t)
    bf = 73.42
    brass = np.tanh(2.2 * (np.sin(2 * np.pi * bf * t) + 0.6 * np.sin(3 * np.pi * bf * t))) * np.exp(-1.4 * t) * 0.35
    attack = np.minimum(t / 0.02, 1.0)
    return add_reverb(((sub * 0.85 + brass) * attack).astype(np.float32), wet=0.35) * 0.72


def sfx_notif_ding(dur: float = 0.45) -> np.ndarray:
    n = int(dur * SAMPLE_RATE)
    t = np.linspace(0, dur, n, endpoint=False)
    n1 = np.sin(2 * np.pi * 1046.5 * t) * np.exp(-11.0 * t)
    t2 = np.maximum(t - 0.11, 0.0)
    n2 = np.sin(2 * np.pi * 1318.5 * t2) * np.exp(-9.0 * t2) * (t >= 0.11)
    return to_stereo((n1 * 0.55 + n2 * 0.7).astype(np.float32)) * 0.5


def sfx_record_scratch(dur: float = 0.58) -> np.ndarray:
    rng = np.random.default_rng(303)
    n = int(dur * SAMPLE_RATE)
    t = np.linspace(0, dur, n, endpoint=False)
    f = 950.0 * np.exp(-3.6 * t) + 320.0 * np.sin(2 * np.pi * 11.0 * t) * np.exp(-2.8 * t)
    phase = 2 * np.pi * np.cumsum(np.maximum(f, 55.0)) / SAMPLE_RATE
    tone = np.tanh(3.0 * np.sin(phase))
    grit = hp_simple(rng.standard_normal(n).astype(np.float32), 7) * 0.55
    env = np.exp(-2.6 * t) * (1.0 - np.exp(-120.0 * t))
    return to_stereo(((tone * 0.65 + grit * 0.55) * env).astype(np.float32)) * 0.68


SFX_MAP = {
    "whoosh": sfx_whoosh,
    "bling": sfx_bling,
    "bump": sfx_bump,
    "car_zoom": sfx_car_zoom,
    "bass_boom": sfx_bass_boom,
    "notif_ding": sfx_notif_ding,
    "record_scratch": sfx_record_scratch,
}


def _piano_note(freq: float, dur: float) -> np.ndarray:
    n = int(dur * SAMPLE_RATE)
    t = np.linspace(0, dur, n, endpoint=False)
    sig = (
        np.sin(2 * np.pi * freq * t) * np.exp(-2.5 * t)
        + 0.45 * np.sin(4 * np.pi * freq * t) * np.exp(-3.8 * t)
        + 0.22 * np.sin(6 * np.pi * freq * t) * np.exp(-5.5 * t)
    )
    return (sig * np.minimum(t / 0.008, 1.0) * 0.45).astype(np.float32)


def _saw_string(freq: float, dur: float) -> np.ndarray:
    n = int(dur * SAMPLE_RATE)
    t = np.linspace(0, dur, n, endpoint=False)
    det = 1.005
    s1 = 2.0 * ((freq * t) % 1.0) - 1.0
    s2 = 2.0 * ((freq * det * t) % 1.0) - 1.0
    s3 = 2.0 * ((freq / det * t) % 1.0) - 1.0
    raw = lp_smooth(((s1 + s2 + s3) / 3.0).astype(np.float32), 17)
    env = np.minimum(t / 0.09, 1.0) * np.minimum((dur - t) / 0.08, 1.0)
    return (raw * env * 0.28).astype(np.float32)


def build_cafe_bgm(dur: float) -> np.ndarray:
    out = np.zeros((int(dur * SAMPLE_RATE), 2), dtype=np.float32)
    chords = [
        [174.61, 220.00, 261.63, 329.63],
        [146.83, 174.61, 220.00, 261.63],
        [196.00, 233.08, 293.66, 349.23],
        [130.81, 196.00, 233.08, 329.63],
    ]
    t, i = 0.0, 0
    while t < dur:
        for k, f in enumerate(chords[i % len(chords)]):
            add_mix(out, _piano_note(f, 1.9) * 0.26, t + k * 0.04, 0.7)
        t += 2.0
        i += 1
    return add_reverb(out, wet=0.25) * 0.52


def build_night_cruise_bgm(dur: float) -> np.ndarray:
    out = np.zeros((int(dur * SAMPLE_RATE), 2), dtype=np.float32)
    bass_notes = [110.0, 110.0, 87.31, 98.0]
    t, idx = 0.0, 0
    while t < dur:
        f = bass_notes[(idx // 4) % len(bass_notes)]
        tt = np.linspace(0, 0.45, int(0.45 * SAMPLE_RATE), endpoint=False)
        add_mix(out, np.sin(2 * np.pi * f * tt) * np.exp(-3.5 * tt) * 0.35, t, 0.7)
        t += 0.52
        idx += 1
    return add_reverb(out, wet=0.22) * 0.48


def build_chase_bgm(dur: float) -> np.ndarray:
    rng = np.random.default_rng(404)
    out = np.zeros((int(dur * SAMPLE_RATE), 2), dtype=np.float32)
    bass_seq = [146.83, 146.83, 174.61, 146.83, 130.81, 130.81, 110.0, 130.81]
    t, i = 0.0, 0
    while t < dur:
        f = bass_seq[i % len(bass_seq)]
        tt = np.linspace(0, 0.18, int(0.18 * SAMPLE_RATE), endpoint=False)
        add_mix(out, np.tanh(2.0 * np.sin(2 * np.pi * f * tt)) * np.exp(-10.0 * tt) * 0.35, t, 0.7)
        if i % 2 == 1:
            hn = int(0.05 * SAMPLE_RATE)
            ht = np.linspace(0, 0.05, hn, endpoint=False)
            add_mix(out, hp_simple(rng.standard_normal(hn).astype(np.float32), 5) * np.exp(-42.0 * ht) * 0.22, t, 0.8)
        t += 0.21
        i += 1
    return out * 0.55


def build_ceo_intro_piano(dur: float) -> np.ndarray:
    out = np.zeros((int(dur * SAMPLE_RATE), 2), dtype=np.float32)
    pad = _saw_string(73.42, dur) * 0.6 + _saw_string(110.0, dur) * 0.45 + _saw_string(174.61, dur) * 0.35
    add_mix(out, pad, 0.0, 0.45)
    for offset, f in [
        (0.0, 293.66), (0.55, 349.23), (1.1, 440.0), (1.65, 554.37),
        (2.15, 587.33), (2.5, 440.0), (2.8, 349.23), (3.1, 440.0),
        (3.35, 523.25), (3.6, 587.33), (3.85, 659.25),
    ]:
        if offset < dur:
            add_mix(out, _piano_note(f, 1.5), offset, 0.9)
    return add_reverb(out, wet=0.42) * 0.72


def build_ceo_trap_drop(dur: float) -> np.ndarray:
    rng = np.random.default_rng(707)
    out = np.zeros((int(dur * SAMPLE_RATE), 2), dtype=np.float32)
    beat = 60.0 / 112.0
    sixteenth = beat / 4.0
    str_mel = [
        (0, 293.66, 2), (2, 440.0, 2), (4, 466.16, 2), (6, 440.0, 2),
        (8, 349.23, 2), (10, 392.0, 2), (12, 349.23, 2), (14, 277.18, 2),
    ]
    bar_t = 0.0
    while bar_t < dur:
        for k_pos in [0.0, 1.5, 2.75]:
            kt = bar_t + k_pos * beat
            if kt < dur:
                tt = np.linspace(0, 0.55, int(0.55 * SAMPLE_RATE), endpoint=False)
                kp = 2 * np.pi * np.cumsum(42.0 + 108.0 * np.exp(-16.0 * tt)) / SAMPLE_RATE
                add_mix(out, np.tanh(1.9 * np.sin(kp)) * np.exp(-4.0 * tt), kt, 0.78)
        st = bar_t + 2.0 * beat
        if st < dur:
            sn = int(0.2 * SAMPLE_RATE)
            tt = np.linspace(0, 0.2, sn, endpoint=False)
            snap = hp_simple(rng.standard_normal(sn).astype(np.float32), 7) * np.exp(-18.0 * tt)
            body = np.sin(2 * np.pi * 195.0 * tt) * np.exp(-22.0 * tt) * 0.45
            add_mix(out, snap + body, st, 0.52)
        for s_idx in range(16):
            ht_start = bar_t + s_idx * sixteenth
            if ht_start >= dur:
                break
            rolls = 2 if s_idx in (10, 11, 14, 15) else 1
            for r in range(rolls):
                rt = ht_start + r * (sixteenth / rolls)
                hn = int(0.045 * SAMPLE_RATE)
                tt = np.linspace(0, 0.045, hn, endpoint=False)
                add_mix(out, hp_simple(rng.standard_normal(hn).astype(np.float32), 3) * np.exp(-52.0 * tt), rt, 0.20 if r == 0 else 0.13)
        for pos16, freq, len16 in str_mel:
            mt = bar_t + pos16 * sixteenth
            if mt < dur:
                md = len16 * sixteenth
                add_mix(out, _saw_string(freq, md), mt, 0.55)
                add_mix(out, _saw_string(freq * 2.0, md), mt, 0.28)
                add_mix(out, _piano_note(freq, md * 1.4), mt, 0.42)
        bar_t += beat * 4.0
    return add_reverb(out, wet=0.28) * 0.72


def build_satrio_swagger(dur: float) -> np.ndarray:
    rng = np.random.default_rng(808)
    out = np.zeros((int(dur * SAMPLE_RATE), 2), dtype=np.float32)
    add_mix(out, sfx_bass_boom(min(dur, 1.5)), 0.0, 0.65)
    for k_t in [0.0, 1.2, 2.4]:
        if k_t < dur:
            tt = np.linspace(0, 0.4, int(0.4 * SAMPLE_RATE), endpoint=False)
            kf = 45.0 + 90.0 * np.exp(-15.0 * tt)
            add_mix(out, np.sin(2 * np.pi * np.cumsum(kf) / SAMPLE_RATE) * np.exp(-4.8 * tt), k_t, 0.55)
    sn = 0.6
    while sn < dur:
        hn = int(0.12 * SAMPLE_RATE)
        tt = np.linspace(0, 0.12, hn, endpoint=False)
        add_mix(out, hp_simple(rng.standard_normal(hn).astype(np.float32), 5) * np.exp(-26.0 * tt) * 0.3, sn, 0.7)
        sn += 1.2
    return add_reverb(out, wet=0.32) * 0.55


def build_crickets(dur: float) -> np.ndarray:
    out = np.zeros((int(dur * SAMPLE_RATE), 2), dtype=np.float32)
    t = 0.2
    while t < dur - 0.3:
        for chirp in range(3):
            ct = t + chirp * 0.075
            cn = int(0.052 * SAMPLE_RATE)
            tt = np.linspace(0, 0.052, cn, endpoint=False)
            add_mix(out, (np.sin(2 * np.pi * 4150.0 * tt) * np.sin(np.pi * tt / 0.052) ** 1.3).astype(np.float32), ct, 0.085)
        t += 0.95
    return out


# ============================================================
# GENERATOR TTS + TEKSTUR SIGN PNG UNTUK BLENDER
# ============================================================

def run_ffmpeg_decode(in_path: str, out_wav: str, af_filter: str = "") -> None:
    cmd = ["ffmpeg", "-y", "-i", in_path]
    if af_filter:
        cmd += ["-af", af_filter]
    cmd += ["-ar", str(SAMPLE_RATE), "-ac", "2", "-sample_fmt", "s16", out_wav]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


async def synth_one_line(text: str, voice: str, pitch: str, rate: str, out_mp3: str) -> None:
    for attempt in range(3):
        try:
            comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
            await asyncio.wait_for(comm.save(out_mp3), timeout=45.0)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 500:
                return
        except Exception as exc:
            print(f"[WARN] edge-tts retry {attempt + 1}: {exc}")
            await asyncio.sleep(1.2)
    raise RuntimeError(f"TTS gagal: {text}")


async def synth_all_lines(story: dict, tmp_dir: str) -> list:
    chars = story["characters"]
    results = []
    for idx, line in enumerate(story["lines"]):
        ch = chars[line["speaker"]]
        pitch = line.get("pitch_override", ch["pitch"])
        rate = line.get("rate_override", ch["rate"])
        fx = line.get("fx_override", ch.get("fx", "none"))
        raw_mp3 = os.path.join(tmp_dir, f"{idx:02d}_{line['id']}.mp3")
        out_wav = os.path.join(tmp_dir, f"{idx:02d}_{line['id']}.wav")
        try:
            await synth_one_line(line["text"], ch["voice"], pitch, rate, raw_mp3)
            af_map = {
                "none": "",
                "satrio_cool": "bass=g=4:f=125,treble=g=-1:f=4000",
                "squad_echo": "aecho=0.8:0.86:30|62:0.42|0.25,bass=g=5:f=115",
                "ceo_echo": "aecho=0.8:0.88:95|190:0.32|0.18,bass=g=4:f=135",
            }
            run_ffmpeg_decode(raw_mp3, out_wav, af_map.get(fx, ""))
        except Exception as exc:
            print(f"[WARN] Fallback hening {line['id']}: {exc}")
            write_wav_float(out_wav, np.zeros((int(max(1.6, len(line["text"]) * 0.058) * SAMPLE_RATE), 2), dtype=np.float32))
        results.append(out_wav)
    return results


def compute_rms_per_frame(mono: np.ndarray, fps: int, total_frames: int, scale: float = 0.65) -> list:
    spf = max(1, int(SAMPLE_RATE / fps))
    vals = []
    for i in range(total_frames):
        s = i * spf
        e = min(s + spf, mono.shape[0])
        vals.append(float(np.sqrt(np.mean(mono[s:e] ** 2) + 1e-12)) if s < mono.shape[0] else 0.0)
    peak = max(vals) if vals else 1.0
    if peak < 1e-6:
        return [0.0] * total_frames
    return [round(min(1.0, v / (peak * scale)), 3) for v in vals]


def find_heavy_font() -> str:
    for pat in ("Montserrat-ExtraBold", "Montserrat-Bold", "Poppins-ExtraBold", "Poppins-Bold"):
        hits = glob.glob(f"/usr/share/fonts/**/{pat}.*", recursive=True)
        hits = [h for h in hits if h.lower().endswith((".ttf", ".otf"))]
        if hits:
            return hits[0]
    return ""


HEAVY_FONT = find_heavy_font()


def load_heavy_font(size: int) -> ImageFont.ImageFont:
    if HEAVY_FONT:
        try:
            return ImageFont.truetype(HEAVY_FONT, size)
        except Exception:
            pass
    return load_font(size)


def load_font(size: int, italic: bool = False) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf" if italic else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def make_sign_png(path: str, title: str, subtitle: str, bg: str, border: str, fg: str, sub_fg: str = "#fde68a") -> None:
    w, h = 512, 180
    img = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(img)
    d.rectangle([8, 8, w - 8, h - 8], outline=border, width=10)
    f1 = load_font(52)
    f2 = load_font(26)
    d.text((w // 2, 68 if subtitle else h // 2), title, fill=fg, font=f1, anchor="mm")
    if subtitle:
        d.text((w // 2, 130), subtitle, fill=sub_fg, font=f2, anchor="mm")
    img.save(path)


def generate_textures(tex_dir: str) -> None:
    os.makedirs(tex_dir, exist_ok=True)
    make_sign_png(os.path.join(tex_dir, "sign_kopi.png"), "KOPI SENJA", "EST. JAKARTA", "#120a07", "#f59e0b", "#fef08a")
    make_sign_png(os.path.join(tex_dir, "sign_kosan.png"), "KOSAN", "TERIMA KOST", "#f8fafc", "#dc2626", "#dc2626", "#334155")
    make_sign_png(os.path.join(tex_dir, "sign_empire.png"), "AKBAR EMPIRE", "999 CABANG • BELI TUNAI", "#1d1305", "#facc15", "#fef08a")
    make_sign_png(os.path.join(tex_dir, "sign_vn.png"), "VN 0:03", "TERKIRIM KE GRUP WA", "#064e3b", "#22c55e", "#ffffff", "#bbf7d0")
    make_sign_png(os.path.join(tex_dir, "sign_stars.png"), "★ ★ ★ ★ ★", "RATING 5.0 WAJIB!", "#ffffff", "#f59e0b", "#d97706", "#065f46")


# ============================================================
# COMPOSITE 4D + SUBTITLE + SPLIT-SCREEN VIA PILLOW
# ============================================================

def hash_val(n: float) -> float:
    x = math.sin(n * 127.1 + 311.7) * 43758.5453123
    return x - math.floor(x)


def hex_rgb(hx: str) -> tuple:
    hx = hx.lstrip("#")
    return tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4))


def draw_rounded_text_pill(draw: ImageDraw.ImageDraw, cx: int, cy: int, text: str, font, bg_rgba, fg_rgb, border_rgba=None):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 22, 10
    rect = [cx - tw // 2 - pad_x, cy - th // 2 - pad_y, cx + tw // 2 + pad_x, cy + th // 2 + pad_y]
    draw.rounded_rectangle(rect, radius=24, fill=bg_rgba, outline=border_rgba, width=3 if border_rgba else 0)
    draw.text((cx, cy), text, fill=fg_rgb, font=font, anchor="mm")


def split_caption_chunks(text: str, max_chars: int = 26) -> list:
    chunks, cur = [], []
    for wd in text.split():
        trial = " ".join(cur + [wd])
        ends_clause = bool(cur) and cur[-1][-1] in ",.?!;:" and len(" ".join(cur)) >= 10
        if cur and (len(trial) > max_chars or ends_clause):
            chunks.append(" ".join(cur))
            cur = [wd]
        else:
            cur.append(wd)
    if cur:
        chunks.append(" ".join(cur))
    return chunks or [text]


def caption_chunk_at(line: dict, t: float) -> str:
    chunks = split_caption_chunks(line["text"])
    weights = [max(3, len(c)) for c in chunks]
    total = float(sum(weights))
    span = max(0.3, line["end"] - line["start"])
    rel_t = min(0.999, max(0.0, (t - line["start"]) / span))
    acc = 0.0
    for c, wt in zip(chunks, weights):
        acc += wt / total
        if rel_t < acc:
            return c
    return chunks[-1]


def draw_caption(d: ImageDraw.ImageDraw, w: int, h: int, scale: float, chunk: str, hl_words: set, cy_frac: float = 0.80) -> int:
    size = max(22, int(58 * scale))
    font = load_heavy_font(size)
    rows = textwrap.wrap(chunk, 16) or [chunk]
    lh = int(size * 1.2)
    y0 = int(h * cy_frac) - (len(rows) * lh) // 2
    stroke = max(3, int(7 * scale))
    space = d.textlength(" ", font=font)
    for i, row in enumerate(rows):
        words = row.split(" ")
        widths = [d.textlength(wd, font=font) for wd in words]
        x = (w - (sum(widths) + space * (len(words) - 1))) / 2.0
        y = y0 + i * lh + lh // 2
        for wd, wwid in zip(words, widths):
            key = re.sub(r"\W+", "", wd.lower())
            col = (255, 214, 10, 255) if key in hl_words else (255, 255, 255, 255)
            d.text((x, y), wd, font=font, fill=col, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
            x += wwid + space
    return y0


def composite_frame(idx: int, t: float, line: dict, payload: dict, frames_dir: str) -> Image.Image:
    w, h = payload["width"], payload["height"]
    scale = w / 720.0
    is_outro = t >= payload["outro_start"]
    is_split = (not is_outro) and line["scene"] in ("punchline", "wa_reply")

    if is_split:
        p_l = os.path.join(frames_dir, f"frame_{idx:04d}_L.jpg")
        p_r = os.path.join(frames_dir, f"frame_{idx:04d}_R.jpg")
        img_l = Image.open(p_l).convert("RGB").resize((w // 2, h), Image.Resampling.BILINEAR)
        img_r = Image.open(p_r).convert("RGB").resize((w - w // 2, h), Image.Resampling.BILINEAR)
        img_l = ImageOps.grayscale(img_l).convert("RGB")
        img = Image.new("RGB", (w, h))
        img.paste(img_l, (0, 0))
        img.paste(img_r, (w // 2, 0))
    else:
        p = os.path.join(frames_dir, f"frame_{idx:04d}.jpg")
        img = Image.open(p).convert("RGB").resize((w, h), Image.Resampling.BILINEAR)

    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    if is_outro:
        rel = min(1.0, max(0.0, (t - payload["outro_start"]) / max(0.4, payload["total_duration"] - payload["outro_start"])))
        alpha = int(min(1.0, rel * 2.5) * 255)
        f_cred = load_font(max(18, int(44 * scale)))
        f_sub = load_font(max(12, int(22 * scale)))
        d.text((w // 2, int(h * 0.48)), payload.get("end_credit", "dibuat bajabesi"), fill=(254, 240, 138, alpha), font=f_cred, anchor="mm")
        d.text((w // 2, int(h * 0.54)), payload.get("title", ""), fill=(203, 213, 225, alpha), font=f_sub, anchor="mm")
        return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")

    bass = payload["bass_levels"][min(idx, len(payload["bass_levels"]) - 1)]
    rel = min(1.0, max(0.0, (t - line["start"]) / max(0.1, line["slot_end"] - line["start"])))

    # Efek 4D: Speed lines saat chase
    if line["scene"] == "chase":
        for i in range(18):
            ang = (i / 18.0) * math.pi * 2.0
            r1 = (170 + (t * 680 + i * 57) % 240) * scale
            r2 = r1 + (65 + hash_val(i) * 70) * scale
            d.line(
                [
                    w / 2 + math.cos(ang) * r1, h / 2 + math.sin(ang) * r1,
                    w / 2 + math.cos(ang) * r2, h / 2 + math.sin(ang) * r2,
                ],
                fill=(224, 242, 254, 115),
                width=max(2, int(3 * scale)),
            )

    # Efek 4D: Shockwave ring bass drop
    if bass > 0.62 and line["scene"] in ("kosan_arrive", "ceo_delulu", "ceo_vn", "twist_satrio"):
        rad = (140 + (t * 360) % 300) * scale
        col = (52, 211, 153, 125) if line["scene"] == "twist_satrio" else (253, 224, 71, 130)
        d.ellipse([w / 2 - rad, h / 2 - 40 * scale - rad, w / 2 + rad, h / 2 - 40 * scale + rad], outline=col, width=max(3, int(7 * scale)))

    # Efek 4D: Flash RGB glitch saat record scratch plot twist
    if line["scene"] == "twist" and rel < 0.35:
        strength = 1.0 - rel / 0.35
        d.rectangle([0, 0, w, h], fill=(255, 255, 255, int(170 * strength)))
        for i in range(7):
            gy = int(hash_val(i * 13 + idx) * h)
            gh = max(6, int((10 + hash_val(i * 7) * 26) * scale))
            c = (255, 0, 90, int(125 * strength)) if i % 2 == 0 else (0, 240, 255, int(125 * strength))
            d.rectangle([0, gy, w, gy + gh], fill=c)

    # Efek Split-Screen: Kaca retak + krik-krik + garis emas
    if is_split:
        pts = [
            [(175, 420), (80, 260), (18, 305)],
            [(175, 420), (290, 240)],
            [(175, 420), (118, 620), (225, 760)],
            [(175, 420), (318, 520)],
        ]
        for chain in pts:
            d.line([(int(x * scale), int(y * scale)) for x, y in chain], fill=(255, 255, 255, 185), width=max(2, int(3 * scale)))
        f_krik = load_font(max(14, int(28 * scale)), italic=True)
        d.text((int(180 * scale), int((225 + math.sin(t * 6) * 8) * scale)), "krik... krik...", fill=(240, 240, 245, 235), font=f_krik, anchor="mm")
        d.rectangle([w // 2 - max(2, int(3 * scale)), 0, w // 2 + max(2, int(3 * scale)), h], fill=(250, 204, 21, 255))

    # Top badge
    if line.get("badge"):
        f_badge = load_font(max(13, int(22 * scale)))
        draw_rounded_text_pill(
            d, w // 2, int(68 * scale), line["badge"], f_badge,
            (10, 14, 24, 218), (254, 240, 138, 255), (250, 204, 21, 185)
        )

    # Popup WA di akhir (dengan pembungkus baris otomatis)
    if line["scene"] == "wa_reply":
        wa_lines = textwrap.wrap(line["text"], width=34)
        wa_lh = max(16, int(28 * scale))
        rx0, ry0, rx1 = int(38 * scale), int(128 * scale), w - int(38 * scale)
        ry1 = ry0 + int(68 * scale) + len(wa_lines) * wa_lh
        d.rounded_rectangle([rx0, ry0, rx1, ry1], radius=int(20 * scale), fill=(24, 37, 45, 242), outline=(37, 211, 102, 255), width=max(2, int(3 * scale)))
        d.text((rx0 + int(22 * scale), ry0 + int(26 * scale)), "Grup WA Kopishop • Rijal", fill=(74, 222, 128, 255), font=load_font(max(11, int(19 * scale))))
        f_wa = load_font(max(13, int(22 * scale)))
        for wi, wtxt in enumerate(wa_lines):
            d.text((rx0 + int(22 * scale), ry0 + int(56 * scale) + wi * wa_lh), wtxt, fill=(233, 237, 239, 255), font=f_wa)

    # Subtitle gaya reels: frasa pendek mengikuti suara, kata kunci kuning, outline hitam
    ch = payload["characters"].get(line["speaker"], {"name": line["speaker"], "color": "#38bdf8"})
    hl_words = set()
    for phrase in line.get("hl", []):
        for wd in phrase.split():
            hl_words.add(re.sub(r"\W+", "", wd.lower()))
    chunk = caption_chunk_at(line, t)
    cap_top = draw_caption(d, w, h, scale, chunk, hl_words, 0.80)
    pill_rgb = hex_rgb(ch.get("color", "#38bdf8"))
    draw_rounded_text_pill(
        d, w // 2, cap_top - int(34 * scale), ch["name"].upper(),
        load_font(max(12, int(20 * scale))), pill_rgb + (255,), (10, 14, 22, 255)
    )

    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


# ============================================================
# MAIN PIPELINE
# ============================================================

def main():
    story = json.loads(Path("story.json").read_text(encoding="utf-8"))
    rcfg = story.get("render", {})
    width = int(rcfg.get("width", 720))
    height = int(rcfg.get("height", 1280))
    fps = int(rcfg.get("fps", 30))
    render_fps = int(rcfg.get("render_fps", 15))
    samples = int(rcfg.get("samples", 24))
    jpeg_q = int(rcfg.get("jpeg_quality", 92))
    test_limit_sec = float(os.environ.get("TEST_LIMIT_SEC") or rcfg.get("test_limit_sec", 0))
    outro_dur = float(story.get("outro_duration", 2.6))
    output_path = story.get("output_path", "output/short_tuan_muda_bpy.mp4")

    work_dir = os.path.abspath("work")
    tex_dir = os.path.join(work_dir, "textures")
    frames_dir = os.path.join(work_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    generate_textures(tex_dir)

    for key, ch_cfg in story["characters"].items():
        gp = ch_cfg.get("glb", "")
        if gp and not os.path.exists(gp):
            print(f"[WARN] GLB '{gp}' untuk {key} tidak ditemukan -> memakai karakter bawaan")
    if not os.path.exists(story.get("audio", {}).get("ceo_bgm_path", "assets/ceo_bgm.mp3")):
        print("[WARN] ceo_bgm.mp3 tidak ditemukan -> memakai musik sintetis")

    with tempfile.TemporaryDirectory() as tmp_dir:
        print("1/4 Sintesis suara multi-karakter via edge-tts...")
        wav_paths = asyncio.run(synth_all_lines(story, tmp_dir))

        cursor = 0.25
        timeline_lines, voice_segments, bgm_spans = [], [], []
        cur_bgm, cur_bgm_start = None, 0.0
        for line, wp in zip(story["lines"], wav_paths):
            wav_data = read_wav_float(wp)
            dur = wav_data.shape[0] / SAMPLE_RATE
            start, end = cursor, cursor + dur
            pause = float(line.get("pause_after", 0.22))
            bgm_key = line.get("bgm", "cafe")
            if bgm_key != cur_bgm:
                if cur_bgm is not None:
                    bgm_spans.append((cur_bgm, cur_bgm_start, start))
                cur_bgm, cur_bgm_start = bgm_key, start
            entry = dict(line)
            entry["start"] = round(start, 3)
            entry["end"] = round(end, 3)
            entry["slot_end"] = round(end + pause, 3)
            timeline_lines.append(entry)
            voice_segments.append((start, wav_data))
            cursor = end + pause
        if cur_bgm is not None:
            bgm_spans.append((cur_bgm, cur_bgm_start, cursor))

        outro_start = cursor
        full_duration = cursor + outro_dur
        total_duration = min(full_duration, test_limit_sec) if test_limit_sec > 0 else full_duration
        total_samples = int(math.ceil(total_duration * SAMPLE_RATE))
        total_frames = int(math.ceil(total_duration * fps))

        print(f"2/4 Merakit audio ({total_duration:.1f} dtk, {total_frames} frame @ {fps} fps, {width}x{height})...")
        vo_bus = np.zeros((total_samples, 2), dtype=np.float32)
        for start, wd in voice_segments:
            add_mix(vo_bus, wd, start, 1.0)

        bgm_bus = np.zeros((total_samples, 2), dtype=np.float32)
        ceo_cfg = story.get("audio", {})
        ceo_mp3 = ceo_cfg.get("ceo_bgm_path", "assets/ceo_bgm.mp3")
        ceo_audio = None
        if ceo_mp3 and os.path.exists(ceo_mp3):
            try:
                ceo_wav = os.path.join(tmp_dir, "ceo_override.wav")
                run_ffmpeg_decode(ceo_mp3, ceo_wav)
                loaded = read_wav_float(ceo_wav)
                s_off = float(ceo_cfg.get("ceo_bgm_start_sec", 0.0))
                if loaded.shape[0] > (s_off + 3.0) * SAMPLE_RATE:
                    loaded = loaded[int(s_off * SAMPLE_RATE):]
                ceo_audio = loaded
                print(f"    -> Memakai BGM kustom dari {ceo_mp3}")
            except Exception as exc:
                print(f"[WARN] Gagal memuat {ceo_mp3}: {exc}")

        ceo_used = False
        ceo_spans = [s for s in bgm_spans if s[0] in ("ceo_intro", "ceo_trap_drop")]
        if ceo_audio is not None and ceo_spans:
            cs, ce = ceo_spans[0][1], ceo_spans[-1][2]
            seg_len = max(1, int((ce - cs) * SAMPLE_RATE))
            seg = ceo_audio[:seg_len].copy() if ceo_audio.shape[0] >= seg_len else np.tile(ceo_audio, (int(math.ceil(seg_len / max(1, ceo_audio.shape[0]))), 1))[:seg_len]
            fade_n = min(int(0.25 * SAMPLE_RATE), seg.shape[0])
            seg[:fade_n] *= np.linspace(0.0, 1.0, fade_n)[:, None]
            add_mix(bgm_bus, seg, cs, float(ceo_cfg.get("ceo_bgm_volume", 0.48)))
            ceo_used = True

        for key, s_sec, e_sec in bgm_spans:
            d = max(0.1, e_sec - s_sec)
            if key == "cafe":
                add_mix(bgm_bus, build_cafe_bgm(d), s_sec, 0.34)
            elif key == "night_cruise":
                add_mix(bgm_bus, build_night_cruise_bgm(d), s_sec, 0.36)
            elif key == "chase":
                add_mix(bgm_bus, build_chase_bgm(d), s_sec, 0.38)
            elif key == "ceo_intro" and not ceo_used:
                add_mix(bgm_bus, build_ceo_intro_piano(d), s_sec, 0.62)
            elif key == "ceo_trap_drop" and not ceo_used:
                add_mix(bgm_bus, build_ceo_trap_drop(d), s_sec, 0.66)
            elif key == "satrio_swagger":
                add_mix(bgm_bus, build_satrio_swagger(d), s_sec, 0.56)
            elif key == "crickets":
                add_mix(bgm_bus, build_crickets(d), s_sec, 0.9)

        add_mix(bgm_bus, sfx_bass_boom(1.4), outro_start, 0.28)
        add_mix(bgm_bus, sfx_bling(0.6), outro_start + 0.12, 0.26)

        sfx_bus = np.zeros((total_samples, 2), dtype=np.float32)
        for entry in timeline_lines:
            for idx_s, sfx_name in enumerate(entry.get("sfx", [])):
                fn = SFX_MAP.get(sfx_name)
                if fn:
                    off = 0.0 if sfx_name in ("bass_boom", "record_scratch", "whoosh") else idx_s * 0.22
                    add_mix(sfx_bus, fn(), entry["start"] + off, 0.85)

        vo_env = np.sqrt(np.mean(vo_bus ** 2, axis=1))
        duck_win = box_smooth((vo_env > 0.02).astype(np.float32), 4401)
        mix = np.tanh((vo_bus * 1.05 + bgm_bus * (1.0 - 0.48 * np.clip(duck_win, 0.0, 1.0))[:, None] + sfx_bus * 0.9) * 1.15) * 0.92
        final_wav = os.path.join(work_dir, "final_mix.wav")
        write_wav_float(final_wav, mix)

        vo_mono = np.mean(vo_bus, axis=1)
        bass_low = box_smooth(np.mean(bgm_bus + sfx_bus * 1.2, axis=1), 181)
        voice_levels = compute_rms_per_frame(vo_mono, fps, total_frames, 0.62)
        bass_levels = compute_rms_per_frame(bass_low, fps, total_frames, 0.72)

        payload = {
            "title": story["title"],
            "width": width,
            "height": height,
            "fps": fps,
            "render_fps": render_fps,
            "samples": samples,
            "denoise": bool(rcfg.get("denoise", True)),
            "view_transform": rcfg.get("view_transform", "Standard"),
            "face_light": float(rcfg.get("face_light", 45.0)),
            "jpeg_quality": jpeg_q,
            "total_duration": round(total_duration, 3),
            "total_frames": total_frames,
            "outro_start": round(outro_start, 3),
            "end_credit": story.get("end_credit", "dibuat bajabesi"),
            "characters": story["characters"],
            "lines": timeline_lines,
            "voice_levels": voice_levels,
            "bass_levels": bass_levels,
        }
        timeline_path = os.path.join(work_dir, "timeline.json")
        Path(timeline_path).write_text(json.dumps(payload, indent=2), encoding="utf-8")

        print("3/4 Menjalankan Blender headless (render_bpy.py)...")
        subprocess.run(
            ["blender", "--background", "--python", "render_bpy.py", "--", timeline_path, frames_dir, tex_dir],
            check=True,
        )

        print("4/4 Menggabungkan overlay 4D, subtitle, dan audio via FFmpeg...")
        ff_err_path = os.path.join(tmp_dir, "ffmpeg.log")
        ff_cmd = [
            "ffmpeg", "-y",
            "-loglevel", "warning",
            "-f", "image2pipe",
            "-vcodec", "mjpeg",
            "-framerate", str(fps),
            "-i", "-",
            "-i", final_wav,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            output_path,
        ]
        sheet_idx = {int(k * (total_frames - 1) / 11) for k in range(12)}
        thumbs = []
        with open(ff_err_path, "wb") as ff_err:
            ff = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stderr=ff_err)
            try:
                for i in range(total_frames):
                    t = i / fps
                    active = find_active_line(timeline_lines, t)
                    comp = composite_frame(i, t, active, payload, frames_dir)
                    comp.save(ff.stdin, format="JPEG", quality=92)
                    if i in sheet_idx:
                        thumbs.append(comp.resize((240, int(240 * height / width)), Image.Resampling.BILINEAR))
            finally:
                if ff.stdin:
                    ff.stdin.close()
            ff.wait()
        if ff.returncode != 0:
            err_txt = Path(ff_err_path).read_text(errors="ignore")[-4000:]
            raise RuntimeError(f"FFmpeg gagal:\n{err_txt}")
        if thumbs:
            tw, th = thumbs[0].size
            sheet = Image.new("RGB", (tw * 4, th * 3), (0, 0, 0))
            for n, im in enumerate(thumbs[:12]):
                sheet.paste(im, ((n % 4) * tw, (n // 4) * th))
            sheet.save(os.path.join(os.path.dirname(output_path) or ".", "preview_sheet.jpg"), quality=88)
        print(f"SELESAI! Video 3D Blender tersimpan di: {output_path}")


if __name__ == "__main__":
    main()
