import argparse
import base64
import functools
import http.server
import json
import math
import shutil
import socketserver
import subprocess
import threading
import time
from pathlib import Path
from typing import Tuple

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "output"
TIMELINE_PATH = OUTPUT_DIR / "timeline.json"
AUDIO_PATH = OUTPUT_DIR / "master_audio.wav"
FINAL_MP4 = OUTPUT_DIR / "kisah_padil_final.mp4"
CONTACT_SHEET = OUTPUT_DIR / "qa_contact_sheet.png"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_local_server(directory: Path) -> Tuple[socketserver.TCPServer, int]:
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def parse_resolution(res: str) -> Tuple[int, int]:
    parts = res.lower().split("x")
    if len(parts) != 2:
        raise ValueError(f"Format resolusi tidak valid: {res}")
    return int(parts[0]), int(parts[1])


def build_contact_sheet(images_info, out_path: Path):
    if not images_info:
        return
    cols = 4
    rows = math.ceil(len(images_info) / cols)
    tw, th = 220, 391
    pad = 14
    label_h = 26
    sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + label_h + pad) + pad), (242, 239, 232))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13)
    except Exception:
        font = ImageFont.load_default()

    for idx, (label, img_bytes) in enumerate(images_info):
        c = idx % cols
        r = idx // cols
        x = pad + c * (tw + pad)
        y = pad + r * (th + label_h + pad)
        from io import BytesIO
        im = Image.open(BytesIO(img_bytes)).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y))
        draw.rectangle([x, y + th, x + tw, y + th + label_h], fill=(54, 62, 70))
        draw.text((x + 6, y + th + 5), label[:26], fill=(248, 246, 242), font=font)

    sheet.save(out_path, "PNG", optimize=True)


def render_video(resolution: str = "720x1280", fps: int = 30, frame_format: str = "png") -> Path:
    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        raise RuntimeError("FFmpeg tidak ditemukan di PATH.")
    if not TIMELINE_PATH.exists() or not AUDIO_PATH.exists():
        raise RuntimeError("timeline.json atau master_audio.wav belum ada. Jalankan build_audio.py dulu.")

    width, height = parse_resolution(resolution)
    timeline = json.loads(TIMELINE_PATH.read_text(encoding="utf-8"))
    total_ms = float(timeline["total_ms"])
    total_frames = int(math.ceil((total_ms / 1000.0) * fps))

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    server, port = start_local_server(ROOT)
    url = f"http://127.0.0.1:{port}/renderer/index.html?render=1"

    use_png = frame_format.lower() == "png"
    in_codec = "png" if use_png else "mjpeg"
    mime = "image/png" if use_png else "image/jpeg"
    quality_arg = "" if use_png else ", 0.94"

    ffmpeg_cmd = [
        ffmpeg_path, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "image2pipe",
        "-vcodec", in_codec,
        "-framerate", str(fps),
        "-i", "pipe:0",
        "-i", str(AUDIO_PATH),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-profile:v", "high",
        "-level", "4.1",
        "-pix_fmt", "yuv420p",
        "-r", str(fps),
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "48000",
        "-movflags", "+faststart",
        "-shortest",
        str(FINAL_MP4),
    ]

    print(f"[video] Mulai render {total_frames} frame ({total_ms/1000:.2f}s) @ {width}x{height} {fps}fps [{frame_format.upper()}]")
    t_start = time.time()
    # Select representative mid-timestamps per key shot for contact sheet
    sheet_targets = {}
    for seg in timeline["segments"]:
        mid = seg["start_ms"] + min(seg["duration_ms"] * 0.55, 1600.0)
        sheet_targets[int(round((mid / 1000.0) * fps))] = f"{seg['id']} {seg['shot']}"
    # Also capture outro card
    outro_f = int(round(((timeline["outro_start_ms"] + 1200.0) / 1000.0) * fps))
    if outro_f < total_frames:
        sheet_targets[outro_f] = "outro credit"
    sheet_captures = []

    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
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
            console_errors = []
            page.on("pageerror", lambda err: console_errors.append(str(err)))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

            page.goto(url, wait_until="networkidle", timeout=60000)
            page.wait_for_function("window.__RENDERER_READY__ === true", timeout=30000)
            page.evaluate("async () => { if (document.fonts && document.fonts.ready) await document.fonts.ready; }")
            page.evaluate(
                "([tl, w, h]) => { window.setRenderConfig({ width: w, height: h }); window.setTimeline(tl); }",
                [timeline, width, height],
            )

            prefix = "data:image/png;base64," if use_png else "data:image/jpeg;base64,"
            js_grab = f"(tMs) => {{ window.renderFrame(tMs); return document.getElementById('stage').toDataURL('{mime}'{quality_arg}); }}"

            report_step = max(1, total_frames // 20)
            for f in range(total_frames):
                t_ms = (f / fps) * 1000.0
                data_url = page.evaluate(js_grab, t_ms)
                b64 = data_url[len(prefix):] if data_url.startswith(prefix) else data_url.split(",", 1)[1]
                raw = base64.b64decode(b64)
                assert proc.stdin is not None
                proc.stdin.write(raw)

                if f in sheet_targets and len(sheet_captures) < 32:
                    sheet_captures.append((sheet_targets[f], raw))

                if (f + 1) % report_step == 0 or (f + 1) == total_frames:
                    elapsed = max(0.01, time.time() - t_start)
                    pct = ((f + 1) / total_frames) * 100.0
                    fps_actual = (f + 1) / elapsed
                    eta = (total_frames - (f + 1)) / max(0.1, fps_actual)
                    print(f"  [{pct:5.1f}%] frame {f+1}/{total_frames} | {fps_actual:.1f} fps | ETA {eta:.0f}s")

            browser.close()
            if console_errors:
                raise RuntimeError("Error JS saat render:\n" + "\n".join(console_errors[:10]))

        if proc.stdin:
            proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg encode gagal (code {ret}):\n{stderr}")
    except Exception:
        if proc.poll() is None:
            proc.kill()
        raise
    finally:
        server.shutdown()

    if sheet_captures:
        build_contact_sheet(sheet_captures, CONTACT_SHEET)
        print(f"[video] Contact sheet QA disimpan: {CONTACT_SHEET} ({len(sheet_captures)} cuplikan)")

    size_mb = FINAL_MP4.stat().st_size / (1024 * 1024)
    print(f"[video] Selesai! {FINAL_MP4} ({size_mb:.2f} MB) dalam {time.time()-t_start:.1f}s")
    return FINAL_MP4


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--resolution", default="720x1280")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--format", default="png", choices=["png", "jpeg"])
    args = ap.parse_args()
    render_video(args.resolution, args.fps, args.format)


if __name__ == "__main__":
    main()
