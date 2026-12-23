#!/usr/bin/env python3
"""
Merender animasi HTML5 Canvas (src/scene.html) frame demi frame
melalui Playwright headless Chromium, mem-pipe langsung ke FFmpeg
dan menggabungkannya dengan build/master_audio.wav menjadi MP4 9:16.
"""

import argparse
import base64
import json
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/project.json")
    parser.add_argument("--timeline", default="build/timeline.json")
    parser.add_argument("--audio", default="build/master_audio.wav")
    parser.add_argument("--scene", default="src/scene.html")
    parser.add_argument("--out-dir", default="build")
    parser.add_argument("--width", type=int, default=0)
    parser.add_argument("--height", type=int, default=0)
    parser.add_argument("--fps", type=int, default=0)
    parser.add_argument("--crf", type=int, default=0)
    parser.add_argument("--credit", default=None)
    parser.add_argument("--hide-credit", action="store_true")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    timeline = json.loads(Path(args.timeline).read_text(encoding="utf-8"))

    width = args.width or int(cfg["video"]["width"])
    height = args.height or int(cfg["video"]["height"])
    fps = args.fps or int(cfg["video"]["fps"])
    crf = args.crf or int(cfg["video"]["crf"])
    jpeg_quality = float(cfg["video"].get("jpeg_quality", 94)) / 100.0

    if args.credit is not None:
        timeline["credit"] = args.credit
    if args.hide_credit:
        timeline["show_credit"] = False

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    output_mp4 = out_dir / f"{cfg['output_name']}_final.mp4"
    thumb_jpg = out_dir / "thumbnail.jpg"

    duration = float(timeline["duration"])
    total_frames = int(round(duration * fps))
    scene_url = Path(args.scene).resolve().as_uri() + "?capture=1"

    print(f"[render] Target: {width}x{height} @ {fps}fps | {duration:.2f}s ({total_frames} frame)")
    t0 = time.time()

    ffmpeg_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps), "-i", "-",
        "-i", str(Path(args.audio).resolve()),
        "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-shortest", "-movflags", "+faststart",
        str(output_mp4),
    ]

    ffmpeg_proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    assert ffmpeg_proc.stdin is not None

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu-sandbox",
            ],
        )
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(scene_url, wait_until="load")
        page.evaluate("() => document.fonts.ready")
        page.evaluate("([tl, w, h]) => window.initTimeline(tl, w, h)", [timeline, width, height])

        # Tangkap thumbnail di momen visual paling dramatis
        thumb_t = float(timeline["cues"].get("thumbnail_time", duration * 0.45))
        thumb_data_url = page.evaluate(
            "([t, q]) => { window.renderFrameAt(t); return window.grabFrameDataUrl(q); }",
            [thumb_t, 0.94],
        )
        thumb_jpg.write_bytes(base64.b64decode(thumb_data_url.split(",", 1)[1]))

        # Render seluruh frame berurutan & kirim langsung ke pipe FFmpeg
        log_every = max(1, total_frames // 12)
        for frame_idx in range(total_frames):
            t_sec = frame_idx / float(fps)
            data_url = page.evaluate(
                "([t, q]) => { window.renderFrameAt(t); return window.grabFrameDataUrl(q); }",
                [t_sec, jpeg_quality],
            )
            jpg_bytes = base64.b64decode(data_url.split(",", 1)[1])
            ffmpeg_proc.stdin.write(jpg_bytes)

            if (frame_idx + 1) % log_every == 0 or frame_idx == total_frames - 1:
                elapsed = time.time() - t0
                pct = 100.0 * (frame_idx + 1) / total_frames
                fps_real = (frame_idx + 1) / max(0.01, elapsed)
                print(f"[render] {frame_idx + 1}/{total_frames} ({pct:.0f}%) | {fps_real:.1f} frame/dtk | {elapsed:.1f}s")

        browser.close()

    ffmpeg_proc.stdin.close()
    ret = ffmpeg_proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg keluar dengan kode error {ret}")

    size_mb = output_mp4.stat().st_size / (1024 * 1024)
    print(f"[render] Selesai! {output_mp4} ({size_mb:.2f} MB) dalam {time.time() - t0:.1f} detik")
    print(f"[render] Thumbnail: {thumb_jpg}")


if __name__ == "__main__":
    main()
