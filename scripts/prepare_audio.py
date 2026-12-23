#!/usr/bin/env python3
"""
Menyiapkan audio master + timeline.json + file subtitle .srt
dari 3 potongan VO (assets/vo/part_01..03.mp3).

Fitur:
- Trim hening berlebih di ujung awal/akhir setiap file (berbasis RMS).
- Deteksi jeda alami internal untuk sinkronisasi subtitle yang akurat.
- Opsi perpanjangan jeda dramatis tepat sebelum kalimat klimaks di part_03.
- Pembuatan drone atmosfer, rintik hujan samar, tetesan air, dan efek retak/longsor
  secara prosedural (jika tidak ada file kustom di assets/sfx/).
- Mastering FFmpeg (EQ hangat, kompresor dekat, reverb tipis, normalisasi loudness).
- Output: build/master_audio.wav, build/master_audio.mp3, build/timeline.json, build/<name>.srt
"""

import argparse
import json
import os
import subprocess
import wave
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from scipy.signal import butter, filtfilt


def run_cmd(cmd: List[str]) -> None:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Perintah gagal: {' '.join(cmd)}\nSTDERR:\n{proc.stderr[-1500:]}"
        )


def decode_to_mono_f32(input_path: Path, sample_rate: int) -> np.ndarray:
    tmp_wav = input_path.with_suffix(".tmp_decode.wav")
    try:
        run_cmd([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(input_path),
            "-ac", "1", "-ar", str(sample_rate), "-c:a", "pcm_s16le",
            str(tmp_wav)
        ])
        with wave.open(str(tmp_wav), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        return data
    finally:
        if tmp_wav.exists():
            tmp_wav.unlink()


def write_wav_stereo(path: Path, left: np.ndarray, right: np.ndarray, sample_rate: int) -> None:
    left_c = np.clip(left, -0.99, 0.99)
    right_c = np.clip(right, -0.99, 0.99)
    interleaved = np.empty(left_c.size * 2, dtype=np.int16)
    interleaved[0::2] = (left_c * 32767.0).astype(np.int16)
    interleaved[1::2] = (right_c * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(interleaved.tobytes())


def write_wav_mono(path: Path, mono: np.ndarray, sample_rate: int) -> None:
    data = (np.clip(mono, -0.99, 0.99) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(data.tobytes())


def compute_rms_envelope(audio: np.ndarray, sr: int, win_ms: float = 20.0) -> Tuple[np.ndarray, int]:
    win = max(1, int(sr * win_ms / 1000.0))
    n_frames = len(audio) // win
    if n_frames == 0:
        return np.array([float(np.sqrt(np.mean(audio ** 2) + 1e-12))]), win
    trimmed = audio[: n_frames * win].reshape(n_frames, win)
    rms = np.sqrt(np.mean(trimmed ** 2, axis=1) + 1e-12)
    return rms, win


def trim_edges(audio: np.ndarray, sr: int, pad_sec: float = 0.08, threshold_ratio: float = 0.03) -> np.ndarray:
    rms, win = compute_rms_envelope(audio, sr, win_ms=15.0)
    peak = float(np.max(rms)) if rms.size else 0.0
    if peak < 1e-5:
        return audio
    thresh = max(peak * threshold_ratio, 0.0025)
    active = np.where(rms >= thresh)[0]
    if active.size == 0:
        return audio
    pad = int(pad_sec * sr)
    start = max(0, int(active[0] * win) - pad)
    end = min(len(audio), int((active[-1] + 1) * win) + pad)
    return audio[start:end]


def detect_pauses(
    audio: np.ndarray,
    sr: int,
    min_pause_sec: float = 0.16,
    threshold_ratio: float = 0.055,
) -> List[Tuple[float, float]]:
    """Mengembalikan daftar (start_sec, end_sec) untuk jeda hening internal."""
    rms, win = compute_rms_envelope(audio, sr, win_ms=20.0)
    peak = float(np.percentile(rms, 95)) if rms.size else 0.0
    if peak < 1e-5:
        return []
    thresh = max(peak * threshold_ratio, 0.004)
    is_silent = rms < thresh
    pauses: List[Tuple[float, float]] = []
    start_idx = None
    frame_sec = win / float(sr)

    for i, val in enumerate(is_silent):
        if val and start_idx is None:
            start_idx = i
        elif not val and start_idx is not None:
            dur = (i - start_idx) * frame_sec
            if dur >= min_pause_sec:
                s_t = start_idx * frame_sec
                e_t = i * frame_sec
                if s_t > 0.25 and e_t < (len(audio) / float(sr)) - 0.25:
                    pauses.append((s_t, e_t))
            start_idx = None
    return pauses


def boost_climax_pause(
    audio: np.ndarray,
    sr: int,
    target_pause_sec: float,
    search_ratio_range: Tuple[float, float] = (0.22, 0.44),
) -> Tuple[np.ndarray, float]:
    """
    Mencari jeda alami di area awal-tengah part_03 (tepat sebelum
    'Jangan tunggu kesabaran manusia itu habis') lalu memperpanjangnya
    bila durasinya masih terlalu rapat.
    """
    dur = len(audio) / float(sr)
    pauses = detect_pauses(audio, sr, min_pause_sec=0.14, threshold_ratio=0.065)
    lo = dur * search_ratio_range[0]
    hi = dur * search_ratio_range[1]
    candidates = [p for p in pauses if lo <= (p[0] + p[1]) * 0.5 <= hi]
    if not candidates:
        return audio, 0.0

    # Pilih jeda terpanjang di rentang kandidat
    best = max(candidates, key=lambda p: p[1] - p[0])
    cur_gap = best[1] - best[0]
    add_sec = target_pause_sec - cur_gap
    if add_sec <= 0.12:
        return audio, 0.0

    mid_sample = int(((best[0] + best[1]) * 0.5) * sr)
    fade_len = min(int(0.018 * sr), mid_sample, len(audio) - mid_sample)
    left = audio[:mid_sample].copy()
    right = audio[mid_sample:].copy()
    if fade_len > 2:
        left[-fade_len:] *= np.linspace(1.0, 0.0, fade_len, dtype=np.float32)
        right[:fade_len] *= np.linspace(0.0, 1.0, fade_len, dtype=np.float32)
    extra = np.zeros(int(add_sec * sr), dtype=np.float32)
    return np.concatenate([left, extra, right]), add_sec


def align_lines_to_pauses(
    lines: List[Dict],
    part_start: float,
    part_dur: float,
    pauses: List[Tuple[float, float]],
) -> List[Dict]:
    """
    Memetakan setiap baris subtitle secara proporsional ke durasi suara,
    lalu menarik batas antar-baris ke jeda hening terdekat bila cocok.
    """
    weights = [max(1.0, float(ln.get("weight_chars", len(ln["text"])))) for ln in lines]
    total_w = sum(weights)

    ideal_boundaries: List[float] = [0.0]
    acc = 0.0
    for w in weights[:-1]:
        acc += w
        ideal_boundaries.append(part_dur * (acc / total_w))
    ideal_boundaries.append(part_dur)

    # Tarik batas dalam ke jeda terdekat jika berada dalam radius wajar
    snapped = [0.0]
    used_pauses = set()
    for idx in range(1, len(ideal_boundaries) - 1):
        ideal_t = ideal_boundaries[idx]
        min_allowed = snapped[-1] + 0.8
        max_allowed = part_dur - 0.6 * (len(ideal_boundaries) - 1 - idx)
        radius = min(1.35, part_dur * 0.14)

        best_idx = None
        best_score = 1e9
        for p_i, (ps, pe) in enumerate(pauses):
            if p_i in used_pauses:
                continue
            mid = (ps + pe) * 0.5
            dist = abs(mid - ideal_t)
            if dist <= radius and min_allowed <= mid <= max_allowed:
                # Beri bonus sedikit untuk jeda lebih panjang
                score = dist - min(0.35, (pe - ps) * 0.4)
                if score < best_score:
                    best_score = score
                    best_idx = p_i

        if best_idx is not None:
            used_pauses.add(best_idx)
            snapped.append((pauses[best_idx][0] + pauses[best_idx][1]) * 0.5)
        else:
            snapped.append(max(min_allowed, min(max_allowed, ideal_t)))
    snapped.append(part_dur)

    result = []
    for i, ln in enumerate(lines):
        s_rel = snapped[i]
        e_rel = snapped[i + 1]
        # Sedikit persempit ekor agar transisi terasa bernapas
        display_end_offset = 0.08 if i < len(lines) - 1 else 0.0
        result.append({
            "id": ln["id"],
            "chapter": ln["chapter"],
            "text": ln["text"],
            "highlight": bool(ln.get("highlight", False)),
            "start": round(part_start + s_rel, 3),
            "end": round(part_start + max(s_rel + 0.45, e_rel - display_end_offset), 3),
            "speech_start": round(part_start + s_rel, 3),
            "speech_end": round(part_start + e_rel, 3),
        })
    return result


def db_to_amp(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def lowpass(sig: np.ndarray, cutoff_hz: float, sr: int, order: int = 3) -> np.ndarray:
    nyq = 0.5 * sr
    norm = min(0.95, max(0.001, cutoff_hz / nyq))
    b, a = butter(order, norm, btype="low")
    return filtfilt(b, a, sig).astype(np.float32)


def bandpass(sig: np.ndarray, low_hz: float, high_hz: float, sr: int, order: int = 2) -> np.ndarray:
    nyq = 0.5 * sr
    lo = min(0.90, max(0.001, low_hz / nyq))
    hi = min(0.95, max(lo + 0.01, high_hz / nyq))
    b, a = butter(order, [lo, hi], btype="band")
    return filtfilt(b, a, sig).astype(np.float32)


def generate_pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    white = rng.standard_normal(n).astype(np.float32)
    # Spectral 1/f shaping in FFT domain (cepat & halus)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n)
    scale = 1.0 / np.maximum(np.sqrt(freqs * n), 1.0)
    scale[0] = 0.0
    pink = np.fft.irfft(spec * scale, n=n).astype(np.float32)
    mx = float(np.max(np.abs(pink))) + 1e-6
    return pink / mx


def synthesize_drone_stereo(duration_sec: float, sr: int, seed: int = 42) -> Tuple[np.ndarray, np.ndarray]:
    n = int(round(duration_sec * sr))
    t = np.arange(n, dtype=np.float32) / float(sr)
    rng = np.random.default_rng(seed)

    # Nada gelap minor rendah (A1 = 55Hz, E2 = 82.4Hz, A2 = 110Hz, C3 = 130.8Hz)
    freqs = [55.0, 82.41, 110.0, 130.81]
    amps = [0.46, 0.28, 0.16, 0.09]
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)

    for f, a in zip(freqs, amps):
        detune = float(rng.uniform(0.10, 0.28))
        lfo = 0.78 + 0.22 * np.sin(2.0 * np.pi * float(rng.uniform(0.05, 0.12)) * t + float(rng.uniform(0, 6.28)))
        left += a * lfo * np.sin(2.0 * np.pi * f * t + float(rng.uniform(0, 6.28)))
        right += a * lfo * np.sin(2.0 * np.pi * (f + detune) * t + float(rng.uniform(0, 6.28)))

    left = lowpass(left, 260.0, sr, order=3)
    right = lowpass(right, 260.0, sr, order=3)
    mx = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-6)
    return left / mx, right / mx


def synthesize_rain_stereo(duration_sec: float, sr: int, seed: int = 7) -> Tuple[np.ndarray, np.ndarray]:
    n = int(round(duration_sec * sr))
    rng = np.random.default_rng(seed)
    left = bandpass(generate_pink_noise(n, rng), 320.0, 4200.0, sr, order=2)
    right = bandpass(generate_pink_noise(n, rng), 320.0, 4200.0, sr, order=2)
    mx = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-6)
    return left / mx, right / mx


def synthesize_droplet(sr: int) -> np.ndarray:
    dur = 0.28
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / float(sr)
    # Chirp naik lembut khas tetesan air ke permukaan wadah
    f0, f1 = 520.0, 1180.0
    freq = f0 * ((f1 / f0) ** (t / dur))
    phase = 2.0 * np.pi * np.cumsum(freq) / float(sr)
    env = np.exp(-t * 22.0) * (1.0 - np.exp(-t * 480.0))
    drop = np.sin(phase) * env
    return (drop * 0.42).astype(np.float32)


def synthesize_crack_collapse(sr: int, seed: int = 99) -> np.ndarray:
    dur = 2.2
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / float(sr)
    rng = np.random.default_rng(seed)

    # Low sub thud / rumble longsor
    rumble = lowpass(generate_pink_noise(n, rng), 135.0, sr, order=3)
    rumble_env = (1.0 - np.exp(-t * 14.0)) * np.exp(-t * 1.45)

    # Serpihan retak tanah singkat di awal
    crack_noise = bandpass(rng.standard_normal(n).astype(np.float32), 700.0, 3200.0, sr, order=2)
    crack_env = np.exp(-t * 18.0) * 0.38
    crack2_env = np.where(t > 0.11, np.exp(-(t - 0.11) * 26.0), 0.0).astype(np.float32) * 0.28

    # Sub sine drop
    f_sub = 78.0 * np.exp(-t * 1.8) + 28.0
    sub_phase = 2.0 * np.pi * np.cumsum(f_sub) / float(sr)
    sub = np.sin(sub_phase) * np.exp(-t * 2.4) * 0.52

    mix = rumble * rumble_env * 0.95 + crack_noise * (crack_env + crack2_env) + sub
    mx = float(np.max(np.abs(mix))) + 1e-6
    return (mix / mx * 0.58).astype(np.float32)


def add_mono_at(left: np.ndarray, right: np.ndarray, sfx: np.ndarray, at_sec: float, sr: int, gain: float = 1.0, pan: float = 0.0) -> None:
    idx = int(round(at_sec * sr))
    if idx >= len(left) or idx + len(sfx) <= 0:
        return
    src_s = max(0, -idx)
    dst_s = max(0, idx)
    length = min(len(sfx) - src_s, len(left) - dst_s)
    if length <= 0:
        return
    l_gain = gain * np.cos((pan + 1.0) * np.pi * 0.25)
    r_gain = gain * np.sin((pan + 1.0) * np.pi * 0.25)
    seg = sfx[src_s : src_s + length]
    left[dst_s : dst_s + length] += seg * l_gain
    right[dst_s : dst_s + length] += seg * r_gain


def format_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000.0)))
    hh = ms_total // 3600000
    mm = (ms_total % 3600000) // 60000
    ss = (ms_total % 60000) // 1000
    ms = ms_total % 1000
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def write_srt(lines: List[Dict], path: Path) -> None:
    blocks = []
    for idx, ln in enumerate(lines, start=1):
        blocks.append(
            f"{idx}\n{format_srt_time(ln['start'])} --> {format_srt_time(ln['end'])}\n{ln['text']}\n"
        )
    path.write_text("\n".join(blocks), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/project.json")
    parser.add_argument("--out-dir", default="build")
    parser.add_argument("--enable-ambience", choices=["auto", "true", "false"], default="auto")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    audio_cfg = cfg["audio"]
    sr = int(audio_cfg.get("sample_rate", 44100))
    enable_amb = audio_cfg.get("enable_ambience", True)
    if args.enable_ambience == "true":
        enable_amb = True
    elif args.enable_ambience == "false":
        enable_amb = False
    enable_sfx = bool(audio_cfg.get("enable_sfx", True))

    gaps = [
        float(audio_cfg.get("gap_01_to_02_sec", 0.55)),
        float(audio_cfg.get("gap_02_to_03_sec", 1.15)),
    ]

    vo_segments: List[np.ndarray] = [np.zeros(int(float(audio_cfg["lead_in_sec"]) * sr), dtype=np.float32)]
    cursor_sec = float(audio_cfg["lead_in_sec"])
    part_timings: List[Dict] = []
    all_lines: List[Dict] = []
    climax_pause_added = 0.0

    for i, part in enumerate(cfg["parts"]):
        p_path = Path(part["file"])
        if not p_path.exists():
            raise FileNotFoundError(f"File audio tidak ditemukan: {p_path}")

        raw = decode_to_mono_f32(p_path, sr)
        cleaned = trim_edges(raw, sr, pad_sec=0.07)

        if part["id"] == "part_03" and bool(audio_cfg.get("boost_climax_pause_in_part_03", True)):
            target_gap = float(audio_cfg.get("target_climax_pause_sec", 1.25))
            cleaned, added = boost_climax_pause(cleaned, sr, target_gap)
            climax_pause_added = added
            if added > 0:
                print(f"[audio] Jeda dramatis part_03 diperpanjang +{added:.2f} detik")

        part_dur = len(cleaned) / float(sr)
        pauses = detect_pauses(cleaned, sr, min_pause_sec=0.14, threshold_ratio=0.06)
        aligned = align_lines_to_pauses(part["lines"], cursor_sec, part_dur, pauses)
        all_lines.extend(aligned)

        part_timings.append({
            "id": part["id"],
            "file": part["file"],
            "start": round(cursor_sec, 3),
            "end": round(cursor_sec + part_dur, 3),
            "duration": round(part_dur, 3),
            "pauses_detected": [[round(ps, 3), round(pe, 3)] for ps, pe in pauses],
        })

        vo_segments.append(cleaned)
        cursor_sec += part_dur

        if i < len(cfg["parts"]) - 1:
            gap_sec = gaps[i] if i < len(gaps) else 0.7
            vo_segments.append(np.zeros(int(gap_sec * sr), dtype=np.float32))
            cursor_sec += gap_sec

    tail_sec = float(audio_cfg.get("tail_out_sec", 3.4))
    vo_segments.append(np.zeros(int(tail_sec * sr), dtype=np.float32))
    total_dur = cursor_sec + tail_sec

    vo_raw = np.concatenate(vo_segments)
    vo_raw_path = out_dir / "vo_raw.wav"
    vo_master_path = out_dir / "vo_master.wav"
    write_wav_mono(vo_raw_path, vo_raw, sr)

    # Mastering suara narasi lewat FFmpeg
    vo_filter = audio_cfg.get(
        "vo_filter",
        "highpass=f=65,bass=g=2.5:f=150,treble=g=-2.5:f=6500,"
        "acompressor=threshold=-19dB:ratio=2.8:attack=20:release=220:makeup=2,"
        "aecho=0.8:0.86:38:0.10,loudnorm=I=-15:TP=-1.5:LRA=9"
    )
    run_cmd([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(vo_raw_path),
        "-af", vo_filter,
        "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le",
        str(vo_master_path)
    ])

    vo_master = decode_to_mono_f32(vo_master_path, sr)
    n_total = len(vo_master)
    total_dur = n_total / float(sr)

    # Cari penanda waktu dramatis untuk visual & audio drop
    line_map = {ln["id"]: ln for ln in all_lines}
    t_water_start = line_map["02_filosofi"]["start"]
    t_overflow = line_map["03a_air_luap"]["start"] + 0.55 * (line_map["03a_air_luap"]["end"] - line_map["03a_air_luap"]["start"])
    t_earth_start = line_map["04a_tanah_diam"]["start"]
    t_crack_start = line_map["04b_tanah_kubur"]["start"]
    t_silence_drop = line_map["05a_klimaks_batas"]["start"]
    t_drop_impact = line_map["05b_klimaks_tetes"]["end"] + 0.05
    t_final_warning = line_map["06a_penutup_peringatan"]["start"]
    t_final_line = line_map["06c_penutup_akhir"]["start"]
    t_vo_end = line_map["06c_penutup_akhir"]["end"]

    # Mulai susun stereo mix
    mix_l = vo_master.copy()
    mix_r = vo_master.copy()

    # Ambience prosedural atau kustom
    if enable_amb:
        t_arr = np.arange(n_total, dtype=np.float32) / float(sr)
        custom_amb = None
        for ext in (".mp3", ".wav", ".m4a"):
            cand = Path(f"assets/sfx/ambience{ext}")
            if cand.exists():
                custom_amb = cand
                break

        if custom_amb is not None:
            print(f"[audio] Memakai ambience kustom: {custom_amb}")
            amb_raw = decode_to_mono_f32(custom_amb, sr)
            if len(amb_raw) < n_total:
                reps = int(np.ceil(n_total / max(1, len(amb_raw))))
                amb_raw = np.tile(amb_raw, reps)
            amb_l = amb_raw[:n_total] * db_to_amp(-22.0)
            amb_r = amb_l.copy()
        else:
            d_l, d_r = synthesize_drone_stereo(total_dur + 0.2, sr)
            r_l, r_r = synthesize_rain_stereo(total_dur + 0.2, sr)
            d_amp = db_to_amp(float(audio_cfg.get("drone_volume_db", -26.0)))
            r_amp = db_to_amp(float(audio_cfg.get("rain_volume_db", -28.0)))
            amb_l = d_l[:n_total] * d_amp + r_l[:n_total] * r_amp
            amb_r = d_r[:n_total] * d_amp + r_r[:n_total] * r_amp

        # Envelope dramatis: masuk pelan -> kuat halus -> MATI TOTAL di kalimat klimaks
        env = np.ones(n_total, dtype=np.float32)
        fade_in_end = min(total_dur, 2.2)
        env = np.where(t_arr < fade_in_end, t_arr / max(0.01, fade_in_end), env)

        # Turun menuju sunyi sebelum "Alam tidak pernah memberi tahu..."
        drop_fade_start = max(0.0, t_silence_drop - 1.2)
        drop_fade_end = max(drop_fade_start + 0.2, t_silence_drop + 0.25)
        in_drop = (t_arr >= drop_fade_start) & (t_arr < drop_fade_end)
        env = np.where(in_drop, 1.0 - (t_arr - drop_fade_start) / (drop_fade_end - drop_fade_start), env)
        env = np.where(t_arr >= drop_fade_end, 0.0, env)

        # Kemunculan gema sangat samar di penutup terakhir lalu padam
        outro_s = t_final_warning + 0.4
        outro_peak = min(total_dur - 1.6, t_final_line + 0.4)
        outro_end = total_dur - 0.5
        if outro_peak > outro_s and outro_end > outro_peak:
            o_in = (t_arr >= outro_s) & (t_arr < outro_peak)
            o_out = (t_arr >= outro_peak) & (t_arr < outro_end)
            env = np.where(o_in, 0.28 * (t_arr - outro_s) / (outro_peak - outro_s), env)
            env = np.where(o_out, 0.28 * (1.0 - (t_arr - outro_peak) / (outro_end - outro_peak)), env)

        mix_l += amb_l * env
        mix_r += amb_r * env

    # SFX tetesan air & retakan/longsoran
    droplet_events: List[float] = []
    if enable_sfx:
        custom_drop = next((Path(f"assets/sfx/droplet{e}") for e in (".mp3", ".wav") if Path(f"assets/sfx/droplet{e}").exists()), None)
        custom_col = next((Path(f"assets/sfx/collapse{e}") for e in (".mp3", ".wav") if Path(f"assets/sfx/collapse{e}").exists()), None)

        drop_sfx = decode_to_mono_f32(custom_drop, sr) if custom_drop else synthesize_droplet(sr)
        col_sfx = decode_to_mono_f32(custom_col, sr) if custom_col else synthesize_crack_collapse(sr)

        # Jadwal tetesan selama babak air & tanah
        cur = t_water_start + 0.8
        step_idx = 0
        while cur < t_silence_drop - 1.1:
            droplet_events.append(round(cur, 3))
            gain = 0.20 if cur < t_earth_start else 0.14
            pan = float((-0.25, 0.22, -0.1, 0.15)[step_idx % 4])
            add_mono_at(mix_l, mix_r, drop_sfx, cur, sr, gain=gain, pan=pan)
            cur += 2.35 if cur < t_earth_start else 2.85
            step_idx += 1

        # Satu tetesan terakhir paling jelas tepat saat hening
        droplet_events.append(round(t_drop_impact, 3))
        add_mono_at(mix_l, mix_r, drop_sfx, t_drop_impact, sr, gain=0.45, pan=0.0)

        # Retakan & longsoran tepat setelah tetes terakhir
        add_mono_at(mix_l, mix_r, col_sfx, t_drop_impact + 0.08, sr, gain=0.58, pan=0.0)

    # Cegah clipping lembut
    peak = max(float(np.max(np.abs(mix_l))), float(np.max(np.abs(mix_r))), 1e-6)
    if peak > 0.94:
        norm = 0.94 / peak
        mix_l *= norm
        mix_r *= norm

    master_wav = out_dir / "master_audio.wav"
    master_mp3 = out_dir / f"{cfg['output_name']}_audio_only.mp3"
    write_wav_stereo(master_wav, mix_l, mix_r, sr)
    run_cmd([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(master_wav),
        "-c:a", "libmp3lame", "-b:a", "192k",
        str(master_mp3)
    ])

    timeline = {
        "title": cfg["title"],
        "credit": cfg.get("credit", ""),
        "show_credit": bool(cfg.get("show_credit", True)),
        "palette": cfg["palette"],
        "duration": round(total_dur, 3),
        "climax_pause_added_sec": round(climax_pause_added, 3),
        "cues": {
            "intro_end": round(t_water_start, 3),
            "water_start": round(t_water_start, 3),
            "overflow_start": round(t_overflow, 3),
            "earth_start": round(t_earth_start, 3),
            "crack_start": round(t_crack_start, 3),
            "silence_drop": round(t_silence_drop, 3),
            "final_drop_start": round(line_map["05b_klimaks_tetes"]["start"], 3),
            "drop_impact": round(t_drop_impact, 3),
            "collapse_start": round(t_drop_impact + 0.05, 3),
            "blackout": round(t_drop_impact + 1.05, 3),
            "final_warning": round(t_final_warning, 3),
            "final_line": round(t_final_line, 3),
            "vo_end": round(t_vo_end, 3),
            "thumbnail_time": round(t_crack_start + 1.8, 3),
        },
        "droplets": droplet_events,
        "parts": part_timings,
        "lines": all_lines,
    }

    timeline_path = out_dir / "timeline.json"
    timeline_path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")

    srt_path = out_dir / f"{cfg['output_name']}.srt"
    write_srt(all_lines, srt_path)

    print(f"[audio] Selesai! Total durasi: {total_dur:.2f} detik")
    print(f"[audio] Output: {master_wav}, {master_mp3}, {timeline_path}, {srt_path}")


if __name__ == "__main__":
    main()
