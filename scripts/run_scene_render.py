#!/usr/bin/env python3
"""Smart headless Blender wrapper: benchmarks EEVEE vs Cycles CPU, auto-picks fastest valid engine, adds Pillow HUD overlays & FFmpeg 24fps encode."""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from generate_assets import render_overlay_card


def is_frame_valid(png_path: Path) -> tuple[bool, str]:
    if not png_path.exists() or png_path.stat().st_size < 1000:
        return False, "file missing or tiny"
    arr = np.asarray(Image.open(png_path).convert("RGB"), dtype=np.float32)
    mean_v = float(arr.mean())
    std_v = float(arr.std())
    if mean_v < 8.0 or std_v < 5.0:
        return False, f"frame too dark/flat (mean={mean_v:.1f}, std={std_v:.1f})"
    return True, f"OK (mean={mean_v:.1f}, std={std_v:.1f})"


def build_blender_cmd(engine: str, scene_id: str, frames_dir: Path, w: int, h: int, fps: int, samples: int, smoke: bool = False):
    script = ROOT / "scripts" / "blender" / "render_scene.py"
    base = [
        "blender", "--background",
        "--python-exit-code", "1",
        "--python", str(script),
        "--",
        "--scene-id", scene_id,
        "--timeline", str(ROOT / "build" / "timeline.json"),
        "--assets-dir", str(ROOT / "assets"),
        "--frames-dir", str(frames_dir),
        "--width", str(w),
        "--height", str(h),
        "--fps", str(fps),
        "--engine", engine,
        "--samples", str(samples),
    ]
    if smoke:
        base.append("--smoke-frame")
    if engine == "eevee" and shutil.which("xvfb-run"):
        return ["xvfb-run", "-a", "-s", "-screen 0 1280x720x24", "env", "LIBGL_ALWAYS_SOFTWARE=1", *base]
    return base


def parse_smoke_seconds(stdout_text: str, wall_fallback: float) -> float:
    m = re.search(r"SMOKE_RENDER_S=([0-9]+(?:\.[0-9]+)?)", stdout_text or "")
    return float(m.group(1)) if m else wall_fallback


def run_smoke_test(engine: str, scene_id: str, frames_dir: Path, w: int, h: int, fps: int, samples: int, timeout_s: int = 180):
    smoke_png = frames_dir / "smoke_0001.png"
    smoke_png.unlink(missing_ok=True)
    cmd = build_blender_cmd(engine, scene_id, frames_dir, w, h, fps, samples, smoke=True)
    print(f"[Runner] Smoke testing {engine.upper()} (samples={samples})...", flush=True)
    t0 = time.perf_counter()
    try:
        res = subprocess.run(cmd, check=False, text=True, capture_output=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        print(f"[Runner] {engine.upper()} smoke test TIMED OUT (>{timeout_s}s)", flush=True)
        return False, float(timeout_s), "timeout"
    wall = time.perf_counter() - t0
    if res.stdout:
        for line in res.stdout.splitlines():
            if any(k in line for k in ("[Blender]", "SMOKE_RENDER_S=")):
                print("  " + line, flush=True)
    if res.returncode != 0:
        err_tail = (res.stderr or "").strip().splitlines()[-3:]
        print(f"[Runner] {engine.upper()} smoke FAILED exit={res.returncode}: {err_tail}", flush=True)
        return False, wall, f"exit={res.returncode}"
    ok, msg = is_frame_valid(smoke_png)
    render_s = parse_smoke_seconds(res.stdout, wall)
    print(f"[Runner] {engine.upper()} smoke: {msg} | render_only={render_s:.2f}s (wall={wall:.2f}s)", flush=True)
    return ok, render_s, msg


def pick_fastest_engine(requested: str, scene_id: str, frames_dir: Path, w: int, h: int, fps: int, prof: dict, est_frames: int):
    e_samples = int(prof["eevee_samples"])
    c_samples = int(prof["cycles_samples"])

    if requested != "auto":
        s = e_samples if requested == "eevee" else c_samples
        return requested, s

    # 1. Smoke-test EEVEE
    e_ok, e_sec, _ = run_smoke_test("eevee", scene_id, frames_dir, w, h, fps, e_samples, timeout_s=150)

    # 2. If EEVEE failed OR takes > 2.5s/frame (common under software llvmpipe), benchmark Cycles CPU too!
    if (not e_ok) or (e_sec > 2.5):
        c_ok, c_sec, c_msg = run_smoke_test("cycles", scene_id, frames_dir, w, h, fps, c_samples, timeout_s=150)
    else:
        c_ok, c_sec, c_msg = False, 9999.0, "skipped (EEVEE already fast)"

    if e_ok and c_ok:
        if c_sec < e_sec:
            chosen, sec, samples = "cycles", c_sec, c_samples
        else:
            chosen, sec, samples = "eevee", e_sec, e_samples
        print(f"[Runner] Auto-benchmark winner: {chosen.upper()} (EEVEE={e_sec:.2f}s/f vs CYCLES={c_sec:.2f}s/f)", flush=True)
    elif e_ok:
        chosen, sec, samples = "eevee", e_sec, e_samples
        print(f"[Runner] Auto-picked EEVEE ({e_sec:.2f}s/f)", flush=True)
    elif c_ok:
        chosen, sec, samples = "cycles", c_sec, c_samples
        print(f"[Runner] Fallback to CYCLES CPU ({c_sec:.2f}s/f)", flush=True)
    else:
        raise SystemExit(f"Both EEVEE and Cycles failed smoke check (cycles={c_msg})")

    est_min = (est_frames * sec) / 60.0
    print(f"[Runner] Estimated render time for ~{est_frames} frames: {est_min:.1f} min", flush=True)
    # Safety valve: if estimated time risks hitting the 60m job timeout, drop samples to keep job green
    if est_min > 35.0 and samples > 4:
        new_samples = max(4, samples // 2)
        print(f"[Runner] Slow CPU detected (est {est_min:.1f}m) -> scaling samples {samples} -> {new_samples}", flush=True)
        samples = new_samples
    return chosen, samples


def split_subtitle(text: str, max_len: int = 58) -> list[str]:
    """Potong di tanda baca supaya subtitle maksimal 2 baris."""
    chunks = []
    for part in re.split(r"(?<=[.,:!?])\s+", text):
        for word_no, word in enumerate(part.split()):
            new_part = word_no == 0 and chunks and len(chunks[-1]) + len(part) + 1 > max_len
            if not chunks or new_part or len(chunks[-1]) + len(word) + 1 > max_len:
                chunks.append(word)
            else:
                chunks[-1] += " " + word
    return chunks


def build_overlay_specs(sc: dict, meta: dict, w: int, h: int, tmp_dir: Path) -> list[dict]:
    """Generate timed transparent PNG overlays (watermark, badges, subtitles) for FFmpeg."""
    specs = []
    handle = meta.get("creator_handle", "@bajabesi")
    dur = float(sc["duration_s"])
    sw = sc.get("badge_switch")

    p_b1 = tmp_dir / "ov_badge_1.png"
    render_overlay_card(w, h, p_b1, badge=sc.get("badge", ""), badge_style=sc.get("badge_style", "none"), subtitle="", speaker_label="", handle=handle)
    if sw:
        t_sw = round(dur * float(sw["at_ratio"]), 3)
        specs.append({"path": p_b1, "t0": 0.0, "t1": t_sw})
        p_b2 = tmp_dir / "ov_badge_2.png"
        render_overlay_card(w, h, p_b2, badge=sw["badge"], badge_style=sw.get("badge_style", "time"), subtitle="", speaker_label="", handle=handle)
        specs.append({"path": p_b2, "t0": t_sw, "t1": dur + 0.5})
    else:
        specs.append({"path": p_b1, "t0": 0.0, "t1": dur + 0.5})

    for i, lt in enumerate(sc.get("line_timings", [])):
        chunks = split_subtitle(lt["text"])
        total = sum(len(c) for c in chunks)
        t = max(0.0, float(lt["start_rel"]) - 0.03)
        span = float(lt["end_rel"]) - t
        for j, chunk in enumerate(chunks):
            p_sub = tmp_dir / f"ov_sub_{i}_{j}.png"
            render_overlay_card(
                w, h, p_sub,
                badge="", badge_style="none",
                subtitle=chunk,
                speaker_label=lt.get("speaker_label", ""),
                handle="",
            )
            t_end = t + span * len(chunk) / total
            t1 = min(dur, t_end + 0.25) if j == len(chunks) - 1 else t_end - 0.001
            specs.append({"path": p_sub, "t0": round(t, 3), "t1": round(t1, 3)})
            t = t_end
    return specs


def encode_clip(sc: dict, meta: dict, frames_dir: Path, out_mp4: Path, w: int, h: int, render_fps: int, tmp_dir: Path, out_fps: int = 24):
    dur = float(sc["duration_s"])
    audio_path = ROOT / sc["audio_wav"]
    overlays = build_overlay_specs(sc, meta, w, h, tmp_dir)

    inputs = [
        "-framerate", str(render_fps),
        "-start_number", "1",
        "-i", str(frames_dir / "frame_%04d.png"),
    ]
    for ov in overlays:
        inputs += ["-i", str(ov["path"])]
    inputs += ["-i", str(audio_path)]

    audio_idx = len(overlays) + 1
    fc_parts = []
    cur_label = "0:v"
    for i, ov in enumerate(overlays, start=1):
        nxt = f"v{i}"
        fc_parts.append(f"[{cur_label}][{i}:v]overlay=0:0:enable='between(t,{ov['t0']:.3f},{ov['t1']:.3f})'[{nxt}]")
        cur_label = nxt

    if sc.get("black_cut_tail"):
        cut_t = max(0.2, dur - float(sc["black_cut_tail"]))
        fc_parts.append(f"[{cur_label}]drawbox=x=0:y=0:w=iw:h=ih:color=black@1:t=fill:enable='gte(t,{cut_t:.3f})'[vblk]")
        cur_label = "vblk"

    fc_parts.append(f"[{cur_label}]format=yuv420p[vout]")
    filter_complex = ";".join(fc_parts)

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        *inputs,
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-map", f"{audio_idx}:a",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-r", str(out_fps),
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
        "-t", f"{dur:.3f}",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene-id", required=True)
    ap.add_argument("--quality", default="hd", choices=["preview", "hd", "fullhd"])
    ap.add_argument("--engine", default="auto", choices=["auto", "eevee", "cycles"])
    ap.add_argument("--output-dir", default=str(ROOT / "build" / "clips"))
    ap.add_argument("--keep-frames", action="store_true")
    args = ap.parse_args()

    with open(ROOT / "build" / "timeline.json", encoding="utf-8") as f:
        timeline = json.load(f)
    sc = next((s for s in timeline["scenes"] if s["id"] == args.scene_id), None)
    if sc is None:
        raise SystemExit(f"Scene not found: {args.scene_id}")

    prof = timeline["meta"]["resolution_profiles"][args.quality]
    w, h, fps = int(prof["width"]), int(prof["height"]), int(prof["fps"])
    est_frames = max(24, int(round(float(sc["duration_s"]) * fps)))

    tmp_root = Path(tempfile.mkdtemp(prefix=f"restu_{args.scene_id}_"))
    frames_dir = tmp_root / "frames"
    ov_dir = tmp_root / "overlays"
    frames_dir.mkdir(parents=True, exist_ok=True)
    ov_dir.mkdir(parents=True, exist_ok=True)

    try:
        chosen_engine, samples = pick_fastest_engine(args.engine, args.scene_id, frames_dir, w, h, fps, prof, est_frames)
        anim_cmd = build_blender_cmd(chosen_engine, args.scene_id, frames_dir, w, h, fps, samples, smoke=False)
        print(f"[Runner] Rendering FULL scene {args.scene_id} with {chosen_engine.upper()} ({w}x{h}@{fps}fps -> 24fps MP4, samples={samples})", flush=True)
        subprocess.run(anim_cmd, check=True)

        rendered = sorted(frames_dir.glob("frame_*.png"))
        if not rendered:
            raise SystemExit("No rendered PNG frames found!")
        print(f"[Runner] Rendered {len(rendered)} frames. Encoding 24fps MP4 with overlays & synced audio...", flush=True)

        out_mp4 = Path(args.output_dir) / f"{args.scene_id}.mp4"
        encode_clip(sc, timeline["meta"], frames_dir, out_mp4, w, h, fps, ov_dir, out_fps=24)
        print(f"[Runner] SUCCESS -> {out_mp4} ({out_mp4.stat().st_size / 1024 / 1024:.2f} MB)", flush=True)
    finally:
        if not args.keep_frames:
            shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    main()
