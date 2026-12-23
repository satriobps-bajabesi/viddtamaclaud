#!/usr/bin/env python3
"""Concatenate all rendered scene MP4 clips cleanly & create visual contact sheet."""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent


def load_font(sz=22):
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def extract_mid_frame(clip: Path, out_jpg: Path):
    # Grab duration using ffprobe
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(clip)],
        capture_output=True, text=True, check=False,
    )
    dur = float(res.stdout.strip()) if res.stdout.strip() else 1.0
    t = max(0.1, dur * 0.45)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(clip), "-frames:v", "1", str(out_jpg)],
        check=True,
    )


def build_contact_sheet(pairs: list[tuple[str, Path]], out_path: Path):
    if not pairs:
        return
    cols = min(4, len(pairs))
    rows = (len(pairs) + cols - 1) // cols
    tw, th = 270, 480
    pad = 16
    sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + 38 + pad) + pad), (18, 22, 30))
    d = ImageDraw.Draw(sheet)
    fnt = load_font(18)

    for idx, (label, img_p) in enumerate(pairs):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = pad + r * (th + 38 + pad)
        if img_p.exists():
            im = Image.open(img_p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(im, (x, y))
        d.text((x + tw // 2, y + th + 19), label, fill=(240, 244, 250), font=fnt, anchor="mm")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, "JPEG", quality=90)
    print(f"[Merge] Contact sheet -> {out_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeline", default=str(ROOT / "build" / "timeline.json"))
    ap.add_argument("--clips-dir", default=str(ROOT / "build" / "clips"))
    ap.add_argument("--output", default=str(ROOT / "build" / "Kisah_Restu_3D_Final.mp4"))
    args = ap.parse_args()

    with open(args.timeline, encoding="utf-8") as f:
        timeline = json.load(f)

    clips_dir = Path(args.clips_dir)
    available = []
    for sc in timeline["scenes"]:
        p = clips_dir / f"{sc['id']}.mp4"
        if p.exists() and p.stat().st_size > 1000:
            available.append((sc, p))

    if not available:
        raise SystemExit(f"Tidak ada clip MP4 ditemukan di {clips_dir}")

    out_mp4 = Path(args.output)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="restu_merge_") as td:
        list_txt = Path(td) / "concat.txt"
        with open(list_txt, "w", encoding="utf-8") as lf:
            for _, p in available:
                lf.write(f"file '{p.resolve().as_posix()}'\n")

        # Re-encode audio softly with loudnorm for balanced phone loudness while copying H.264 stream cleanly
        # Audio digabung dari WAV asli (tanpa jeda/klik AAC antar scene)
        wav_txt = Path(td) / "audio.txt"
        with open(wav_txt, "w", encoding="utf-8") as wf:
            for sc, _ in available:
                wf.write(f"file '{(ROOT / sc['audio_wav']).resolve().as_posix()}'\n")
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(list_txt),
            "-f", "concat", "-safe", "0", "-i", str(wav_txt),
            "-map", "0:v", "-map", "1:a",
            "-c:v", "copy",
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            "-movflags", "+faststart",
            str(out_mp4),
        ]
        subprocess.run(cmd, check=True)
        print(f"[Merge] FINAL VIDEO -> {out_mp4} ({len(available)} scene, {out_mp4.stat().st_size / 1024 / 1024:.2f} MB)")

        # Build contact sheet thumbnails
        pairs = []
        for sc, p in available:
            jp = Path(td) / f"{sc['id']}.jpg"
            extract_mid_frame(p, jp)
            pairs.append((f"{sc['order']:02d}. {sc['id'].replace('scene_', '')}", jp))
        build_contact_sheet(pairs, out_mp4.parent / "contact_sheet.jpg")


if __name__ == "__main__":
    main()
