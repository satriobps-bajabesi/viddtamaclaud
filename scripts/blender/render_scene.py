"""Blender CLI entrypoint: builds & renders a single scene PNG sequence from timeline.json."""
import argparse
import json
import os
import sys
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
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--engine", default="auto", choices=["auto", "eevee", "cycles"])
    ap.add_argument("--samples", type=int, default=16)
    ap.add_argument("--smoke-frame", action="store_true", help="Only render frame 1 for brightness/sanity check")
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
    print(f"[Blender] Scene={args.scene_id} | Version={bpy.app.version_string} | Engine={chosen_engine} | {args.width}x{args.height}@{args.fps}fps")

    build_scene_by_id(scene, scene_meta, timeline["meta"], Path(args.assets_dir), args.fps)

    scene.render.use_file_extension = True
    scene.render.use_overwrite = True
    scene.render.filepath = str(frames_dir / "frame_")
    if args.smoke_frame:
        scene.frame_set(1)
        scene.render.filepath = str(frames_dir / "smoke_0001.png")
        bpy.ops.render.render(write_still=True)
        print(f"[Blender] Smoke frame rendered: {scene.render.filepath}")
    else:
        print(f"[Blender] Rendering frames {scene.frame_start}..{scene.frame_end} -> {frames_dir}")
        bpy.ops.render.render(animation=True)
        print("[Blender] Done rendering animation.")


if __name__ == "__main__":
    main()
