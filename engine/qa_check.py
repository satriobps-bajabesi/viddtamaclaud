import json
import math
import shutil
import subprocess
import wave
from pathlib import Path
from typing import List

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "output"
TIMELINE_PATH = OUTPUT_DIR / "timeline.json"
AUDIO_PATH = OUTPUT_DIR / "master_audio.wav"
FINAL_MP4 = OUTPUT_DIR / "kisah_padil_final.mp4"
REPORT_PATH = OUTPUT_DIR / "qa_report.json"


def paginate_words(words: List[str], max_chars_per_line: int = 30, max_lines: int = 2) -> List[List[str]]:
    """Matches renderer/subtitles.js pagination rule strictly."""
    lines = []
    cur = []
    cur_len = 0
    for w in words:
        add = len(w) if not cur else (len(w) + 1)
        if cur and cur_len + add > max_chars_per_line:
            lines.append(" ".join(cur))
            cur = [w]
            cur_len = len(w)
        else:
            cur.append(w)
            cur_len += add
    if cur:
        lines.append(" ".join(cur))
    pages = []
    for i in range(0, len(lines), max_lines):
        pages.append(lines[i:i + max_lines])
    return pages


def ffprobe_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe or not path.exists():
        return -1.0
    out = subprocess.check_output([
        ffprobe, "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ], text=True).strip()
    return float(out)


def run_qa(check_video: bool = True) -> dict:
    tl = json.loads(TIMELINE_PATH.read_text(encoding="utf-8"))
    segs = tl["segments"]
    issues = []

    # 1. Zero voice overlap check
    overlaps = 0
    for a, b in zip(segs, segs[1:]):
        if a["end_ms"] > b["start_ms"] + 0.5:
            overlaps += 1
            issues.append(f"OVERLAP: {a['id']} ends {a['end_ms']}ms > {b['id']} starts {b['start_ms']}ms")

    # 2. Check master audio peak & clipping
    with wave.open(str(AUDIO_PATH), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
        sr = wf.getframerate()
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    peak = float(np.max(np.abs(samples)))
    peak_db = 20.0 * math.log10(max(1e-6, peak))
    clip_count = int(np.count_nonzero(np.abs(samples) >= 0.998))
    if clip_count > 0:
        issues.append(f"CLIPPING: {clip_count} sample >= 0.998")

    # 3. Check speakers & subtitle pagination stability
    speakers = sorted({s["speaker"] for s in segs})
    max_lines_seen = 0
    max_line_chars = 0
    for s in segs:
        pages = paginate_words(s["text"].split(), 30, 2)
        for pg in pages:
            max_lines_seen = max(max_lines_seen, len(pg))
            for ln in pg:
                max_line_chars = max(max_line_chars, len(ln))
    if max_lines_seen > 2:
        issues.append(f"SUBTITLE: ditemukan halaman dengan {max_lines_seen} baris (>2)")

    # 4. Audio-video duration sync check
    audio_dur = samples.size / sr
    video_dur = None
    sync_diff = None
    if check_video and FINAL_MP4.exists():
        video_dur = ffprobe_duration(FINAL_MP4)
        if video_dur > 0:
            sync_diff = round(abs(video_dur - audio_dur), 3)
            if sync_diff > 0.35:
                issues.append(f"SYNC: durasi video ({video_dur:.2f}s) != audio ({audio_dur:.2f}s)")

    report = {
        "status": "PASS" if not issues else "WARN",
        "segments_count": len(segs),
        "unique_speakers": speakers,
        "voice_overlaps": overlaps,
        "audio_duration_s": round(audio_dur, 3),
        "video_duration_s": round(video_dur, 3) if video_dur else None,
        "av_sync_diff_s": sync_diff,
        "peak_dbfs": round(peak_db, 2),
        "clipped_samples": clip_count,
        "subtitle_max_lines": max_lines_seen,
        "subtitle_max_chars_per_line": max_line_chars,
        "issues": issues,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[qa] Status: {report['status']} | Overlaps: {overlaps} | Clips: {clip_count} | Peak: {peak_db:.2f} dBFS | Max Sub Lines: {max_lines_seen}")
    if issues:
        for it in issues:
            print(f"  - {it}")
    return report


if __name__ == "__main__":
    run_qa(check_video=True)
