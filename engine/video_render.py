"""Deterministic Canvas2D headless Chromium renderer piped straight into FFmpeg."""

from __future__ import annotations
import base64
import json
import subprocess
import time
from pathlib import Path


def render_video_from_timeline(
    root: Path,
    mode: str = "final",
    fps: int | None = None,
    output_mp4: Path | None = None,
) -> Path:
    from playwright.sync_api import sync_playwright

    tl_path = root / "build" / "timeline.json"
    wav_path = root / "build" / "master_audio.wav"
    renderer_html = root / "renderer" / "index.html"
    if not tl_path.exists():
        raise FileNotFoundError(f"timeline.json tidak ditemukan: {tl_path}")
    if not wav_path.exists():
        raise FileNotFoundError(f"master_audio.wav tidak ditemukan: {wav_path}")

    timeline = json.loads(tl_path.read_text(encoding="utf-8"))
    meta = timeline["meta"]
    use_fps = int(fps or meta["fps"])
    total_frames = int(timeline["meta"]["total_frames"])

    if mode == "preview":
        out_w, out_h = 540, 960
        mime, codec, crf, preset, jpeg_q = "image/jpeg", "mjpeg", "23", "veryfast", 0.90
    else:
        out_w, out_h = int(meta["width"]), int(meta["height"])
        mime, codec, crf, preset, jpeg_q = "image/png", "png", "20", "fast", 1.0

    out_dir = root / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    mp4_path = output_mp4 or (out_dir / "kisah_padil_galatama.mp4")
    ffmpeg_log = root / "build" / "ffmpeg_render.log"

    ffmpeg_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
        "-f", "image2pipe", "-vcodec", codec, "-framerate", str(use_fps), "-i", "-",
        "-i", str(wav_path),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", preset, "-crf", crf,
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-shortest", "-movflags", "+faststart",
        str(mp4_path),
    ]

    t0 = time.time()
    print(f"[RENDER] Mode={mode} ({out_w}x{out_h} @ {use_fps}fps), total_frames={total_frames}, codec={codec}")

    with open(ffmpeg_log, "w", encoding="utf-8") as log_fh:
        proc = subprocess.Popen(
            ffmpeg_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=log_fh,
        )
        assert proc.stdin is not None
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    headless=True,
                    args=[
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        "--disable-gpu-sandbox",
                        "--mute-audio",
                    ],
                )
                page = browser.new_page(
                    viewport={"width": out_w, "height": out_h},
                    device_scale_factor=1,
                )
                page.goto(renderer_html.resolve().as_uri(), wait_until="load")
                page.evaluate(
                    "([tl, w, h]) => window.initTimeline(tl, w, h)",
                    [timeline, out_w, out_h],
                )
                page.wait_for_function("() => window.__PADIL_READY__ === true", timeout=15000)

                step_report = max(1, total_frames // 12)
                for idx in range(total_frames):
                    data_url: str = page.evaluate(
                        "([i, m, q]) => window.renderFrameToDataURL(i, m, q)",
                        [idx, mime, jpeg_q],
                    )
                    header, b64 = data_url.split(",", 1)
                    if not b64:
                        raise RuntimeError(f"Frame {idx} kosong ({header})")
                    proc.stdin.write(base64.b64decode(b64))
                    if (idx + 1) % step_report == 0 or idx == total_frames - 1:
                        elapsed = time.time() - t0
                        rate = (idx + 1) / max(0.01, elapsed)
                        print(f"[RENDER] {idx + 1}/{total_frames} ({(idx + 1) * 100 // total_frames}%) - {rate:.1f} fps")

                browser.close()
        finally:
            proc.stdin.close()
            rc = proc.wait()

    if rc != 0:
        err_txt = ffmpeg_log.read_text(encoding="utf-8", errors="ignore")
        raise RuntimeError(f"FFmpeg gagal (code={rc}): {err_txt[-1200:]}")
    print(f"[RENDER] Selesai dalam {time.time() - t0:.1f}s -> {mp4_path}")
    return mp4_path
