"""Blender CLI entrypoint: builds & renders a single scene PNG sequence from timeline.json."""
import argparse
import json
import sys
import time
from pathlib import Path

# Allow importing scripts.blender when launched via `blender --background --python`
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import bpy
from blender.compat import reset_scene, configure_render
from blender.scenes import build_scene_by_id


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene-id", required=True)
    ap.add_argument("--timeline", default=str(REPO_ROOT / "build" / "timeline.json"))
    ap.add_argument("--assets-dir", default=str(REPO_ROOT / "assets"))
    ap.add_argument("--frames-dir", required=True)
    ap.add_argument("--width", type=int, default=720)
    ap.add_argument("--height", type=int, default=1280)
    ap.add_argument("--fps", type=int, default=15)
    ap.add_argument("--engine", default="auto", choices=["auto", "eevee", "cycles"])
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--smoke-frame", action="store_true", help="Only render frame 1 for brightness & speed check")
    return ap.parse_args(argv)


def main():
    args = parse_args()
    with open(args.timeline, encoding="utf-8") as f:
        timeline = json.load(f)

    scene_meta = next((s for s in timeline["scenes"] if s["id"] == args.scene_id), None)
    if scene_meta is None:
        raise SystemExit(f"Scene '{args.scene_id}' not found in {args.timeline}")

    frames_dir = Path(args.frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)

    scene = reset_scene()
    chosen_engine = configure_render(
        scene,
        width=args.width,
        height=args.height,
        fps=args.fps,
        engine=args.engine,
        samples=args.samples,
    )
    print(
        f"[Blender] Scene={args.scene_id} | Version={bpy.app.version_string} | "
        f"Engine={chosen_engine} | {args.width}x{args.height}@{args.fps}fps | samples={args.samples}",
        flush=True,
    )

    t_build = time.perf_counter()
    build_scene_by_id(scene, scene_meta, timeline["meta"], Path(args.assets_dir), args.fps)
    print(f"[Blender] Scene built in {time.perf_counter() - t_build:.2f}s", flush=True)

    scene.render.use_file_extension = True
    scene.render.use_overwrite = True
    scene.render.filepath = str(frames_dir / "frame_")
    if args.smoke_frame:
        scene.frame_set(1)
        scene.render.filepath = str(frames_dir / "smoke_0001.png")
        t0 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        dt = time.perf_counter() - t0
        print(f"SMOKE_RENDER_S={dt:.3f}", flush=True)
        print(f"[Blender] Smoke frame rendered in {dt:.2f}s -> {scene.render.filepath}", flush=True)
    else:
        total_frames = max(1, int(scene.frame_end) - int(scene.frame_start) + 1)
        t_start = time.perf_counter()
        state = {"count": 0, "last": t_start}

        def on_frame_write(sc, _deps=None):
            now = time.perf_counter()
            state["count"] += 1
            done = state["count"]
            dt = now - state["last"]
            state["last"] = now
            avg = (now - t_start) / done
            eta_m = (total_frames - done) * avg / 60.0
            if done <= 3 or done % 10 == 0 or done == total_frames:
                print(
                    f"[Blender] Frame {done}/{total_frames} (f={sc.frame_current}) | "
                    f"dt={dt:.2f}s | avg={avg:.2f}s/f | ETA={eta_m:.1f}m",
                    flush=True,
                )

        bpy.app.handlers.render_write.append(on_frame_write)
        print(
            f"[Blender] Rendering frames {scene.frame_start}..{scene.frame_end} "
            f"({total_frames} frames) -> {frames_dir}",
            flush=True,
        )
        try:
            bpy.ops.render.render(animation=True)
        finally:
            if on_frame_write in bpy.app.handlers.render_write:
                bpy.app.handlers.render_write.remove(on_frame_write)
        total_m = (time.perf_counter() - t_start) / 60.0
        print(f"[Blender] Done rendering animation in {total_m:.2f}m.", flush=True)


if __name__ == "__main__":
    main()
