"""Multi-character TTS synthesis (edge-tts), phonetic tuning, silence trim & lip-sync."""

from __future__ import annotations
import asyncio
import os
import re
import subprocess
import tempfile
import wave
from pathlib import Path
import numpy as np

PAUSE_RE = re.compile(r"\[pause:([0-9]*\.?[0-9]+)\]", flags=re.IGNORECASE)


def apply_pronunciation(text: str, replacements: dict[str, str]) -> str:
    """Replace domain terms with Indonesian phonetic spellings for TTS only."""
    if not replacements:
        return text
    out = text
    # Longest key first to prevent partial shadowing (e.g. "RW 08" before "RW")
    for src in sorted(replacements.keys(), key=len, reverse=True):
        dst = replacements[src]
        pattern = re.compile(r"(?<!\w)" + re.escape(src) + r"(?!\w)")
        out = pattern.sub(dst, out)
    return out


def split_pause_segments(text: str, ellipsis_pause_sec: float = 0.22) -> list[tuple[str, float]]:
    """Split text into [(spoken_chunk, pause_after_sec), ...]."""
    chunks: list[tuple[str, float]] = []
    pos = 0
    for m in PAUSE_RE.finditer(text):
        part = text[pos:m.start()].strip()
        pause_s = max(0.05, min(2.0, float(m.group(1))))
        if part:
            chunks.append((part, pause_s))
        elif chunks:
            prev_txt, prev_p = chunks[-1]
            chunks[-1] = (prev_txt, prev_p + pause_s)
        pos = m.end()
    tail = text[pos:].strip()
    if tail:
        chunks.append((tail, 0.0))

    if not ellipsis_pause_sec or ellipsis_pause_sec <= 0:
        return chunks

    expanded: list[tuple[str, float]] = []
    for seg_txt, p_after in chunks:
        subparts = re.split(r"\.{3,}", seg_txt)
        subparts = [s.strip() for s in subparts if s.strip()]
        for i, sp in enumerate(subparts):
            wait = ellipsis_pause_sec if i < len(subparts) - 1 else p_after
            expanded.append((sp, wait))
    return expanded


def trim_silence(
    pcm: np.ndarray,
    sr: int,
    threshold_db: float = -42.0,
    pad_head_ms: float = 35.0,
    pad_tail_ms: float = 55.0,
) -> np.ndarray:
    """Trim dead silence at head and tail without clipping consonants."""
    if pcm.size == 0:
        return pcm
    thresh = 10.0 ** (threshold_db / 20.0)
    idx = np.where(np.abs(pcm) > thresh)[0]
    if idx.size == 0:
        return np.zeros(int(0.08 * sr), dtype=np.float32)
    head = max(0, int(idx[0] - (pad_head_ms / 1000.0) * sr))
    tail = min(pcm.size, int(idx[-1] + (pad_tail_ms / 1000.0) * sr))
    return pcm[head:tail].astype(np.float32)


def normalize_rms(pcm: np.ndarray, target_rms: float = 0.17, peak_cap: float = 0.9) -> np.ndarray:
    if pcm.size == 0:
        return pcm
    rms = float(np.sqrt(np.mean(pcm * pcm) + 1e-12))
    if rms < 1e-5:
        return pcm.astype(np.float32)
    scaled = pcm * (target_rms / rms)
    peak = float(np.max(np.abs(scaled)))
    if peak > peak_cap:
        scaled *= peak_cap / peak
    return scaled.astype(np.float32)


def extract_mouth_envelope(pcm: np.ndarray, sr: int, fps: int) -> list[int]:
    """Compute smooth 0..100 lip-sync amplitude per video frame."""
    if pcm.size == 0:
        return [0]
    hop = max(1, int(round(sr / float(fps))))
    n_frames = max(1, int(np.ceil(pcm.size / float(hop))))
    raw = np.zeros(n_frames, dtype=np.float32)
    for i in range(n_frames):
        s = i * hop
        e = min(pcm.size, s + hop)
        if e > s:
            raw[i] = float(np.sqrt(np.mean(pcm[s:e] ** 2)))
    p95 = float(np.percentile(raw[raw > 0.004], 95)) if np.any(raw > 0.004) else 0.1
    p95 = max(p95, 0.04)
    norm = np.clip((raw - 0.008) / p95, 0.0, 1.0)
    # Fast attack, gentle release
    smooth = np.zeros_like(norm)
    val = 0.0
    for i, x in enumerate(norm):
        if x > val:
            val = 0.72 * x + 0.28 * val
        else:
            val = 0.35 * x + 0.65 * val
        smooth[i] = val
    return [int(round(min(1.0, max(0.0, v)) * 100)) for v in smooth]


def decode_audio_to_pcm(audio_path: Path, sr: int = 44100) -> np.ndarray:
    cmd = [
        "ffmpeg", "-v", "error", "-y", "-i", str(audio_path),
        "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"
    ]
    res = subprocess.run(cmd, capture_output=True, check=True)
    pcm_i16 = np.frombuffer(res.stdout, dtype=np.int16)
    return (pcm_i16.astype(np.float32) / 32768.0).astype(np.float32)


async def _edge_save_async(
    text: str, voice: str, rate: str, pitch: str, volume: str, out_mp3: Path
) -> None:
    import edge_tts
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch, volume=volume)
    await comm.save(str(out_mp3))


def synth_edge_tts_chunk(
    text: str,
    profile: dict,
    sr: int = 44100,
    retries: int = 4,
) -> np.ndarray:
    voice = profile.get("voice", "id-ID-ArdiNeural")
    rate = profile.get("rate", "+0%")
    pitch = profile.get("pitch", "+0Hz")
    volume = profile.get("volume", "+0%")
    last_err: Exception | None = None

    with tempfile.TemporaryDirectory() as td:
        mp3_path = Path(td) / "chunk.mp3"
        for attempt in range(1, retries + 1):
            try:
                use_voice = voice if attempt <= 2 else "id-ID-ArdiNeural"
                use_rate = rate if attempt <= 2 else "+0%"
                use_pitch = pitch if attempt <= 2 else "+0Hz"
                asyncio.run(_edge_save_async(text, use_voice, use_rate, use_pitch, volume, mp3_path))
                if mp3_path.exists() and mp3_path.stat().st_size > 200:
                    pcm = decode_audio_to_pcm(mp3_path, sr=sr)
                    return trim_silence(pcm, sr=sr)
                raise RuntimeError("Output MP3 kosong dari edge-tts")
            except Exception as exc:
                last_err = exc
                if attempt < retries:
                    import time
                    time.sleep(0.8 * attempt)
    raise RuntimeError(f"edge-tts gagal untuk '{text[:40]}...': {last_err}")


def synth_fallback_speech_pcm(text: str, sr: int = 44100, base_freq_hz: float = 150.0) -> np.ndarray:
    """Offline placeholder cadence generator (ONLY used when allow_tts_fallback=True)."""
    words = [w for w in re.split(r"\s+", text.strip()) if w]
    dur = max(0.75, min(6.5, len(words) * 0.27))
    n = int(dur * sr)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    syl_rate = 4.6
    syllable_env = np.clip(0.55 + 0.55 * np.sin(2 * np.pi * syl_rate * t), 0.0, 1.0) ** 1.4
    pitch_curve = base_freq_hz * (1.0 + 0.14 * np.sin(2 * np.pi * 1.4 * t))
    phase = 2 * np.pi * np.cumsum(pitch_curve) / sr
    wave_sig = (
        0.55 * np.sin(phase)
        + 0.28 * np.sin(2 * phase)
        + 0.14 * np.sin(3 * phase)
    )
    out = wave_sig * syllable_env
    # Gentle edge fades
    fade = min(int(0.03 * sr), n // 6)
    if fade > 0:
        out[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
        out[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    return (out * 0.35).astype(np.float32)


def synthesize_line(
    display_text: str,
    tts_override: str | None,
    profile: dict,
    pronunciation_cfg: dict,
    sr: int = 44100,
    allow_fallback: bool = False,
) -> tuple[np.ndarray, bool, str, list[float]]:
    """
    Returns (pcm, used_fallback, spoken_debug, chunk_durations_sec).
    chunk_durations_sec gives timing weights across [pause:...] pieces.
    """
    raw_spoken = tts_override if tts_override else display_text
    replacements = pronunciation_cfg.get("replacements", {})
    ellipsis_pause = float(pronunciation_cfg.get("ellipsis_pause_sec", 0.22))
    segments = split_pause_segments(raw_spoken, ellipsis_pause_sec=ellipsis_pause)
    if not segments:
        segments = [(display_text, 0.0)]

    pieces: list[np.ndarray] = []
    spoken_log: list[str] = []
    chunk_durs: list[float] = []
    used_fallback = False

    for chunk_txt, pause_after in segments:
        phonetic = apply_pronunciation(chunk_txt, replacements)
        spoken_log.append(f"{phonetic}" + (f" [+{pause_after:.2f}s]" if pause_after > 0 else ""))
        try:
            pcm = synth_edge_tts_chunk(phonetic, profile=profile, sr=sr)
        except Exception:
            if not allow_fallback:
                raise
            used_fallback = True
            pcm = synth_fallback_speech_pcm(
                phonetic,
                sr=sr,
                base_freq_hz=float(profile.get("fallback_freq_hz", 150.0)),
            )
        pieces.append(pcm)
        chunk_durs.append(pcm.size / float(sr))
        if pause_after > 0:
            pieces.append(np.zeros(int(round(pause_after * sr)), dtype=np.float32))

    full_pcm = np.concatenate(pieces) if pieces else np.zeros(int(0.2 * sr), dtype=np.float32)
    target_rms = float(profile.get("target_rms", 0.17))
    full_pcm = normalize_rms(full_pcm, target_rms=target_rms)
    return full_pcm, used_fallback, " | ".join(spoken_log), chunk_durs


def write_wav_mono16(path: Path, pcm: np.ndarray, sr: int = 44100) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(pcm, -1.0, 1.0)
    data = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(data.tobytes())
