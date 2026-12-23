#!/usr/bin/env python3
"""One-command runner for local workstation or Google Colab (GPU/CPU)."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(cmd):
    print("\n>>>", " ".join(str(x) for x in cmd))
    subprocess.run([str(x) for x in cmd], check=True)


def main():
    ap = argparse.ArgumentParser(description="Render full 3D video: Jangan Pernah Manasin Motor di Atas Kuali")
    ap.add_argument("--quality", default="hd", choices=["preview", "hd", "fullhd"])
    ap.add_argument("--engine", default="auto", choices=["auto", "eevee", "cycles"])
    ap.add_argument("--only", default="", help="Render only 1 scene_id for quick testing")
    ap.add_argument("--skip-prep", action="store_true")
    args = ap.parse_args()

    if not args.skip_prep:
        run([sys.executable, ROOT / "scripts" / "generate_assets.py"])
        run([sys.executable, ROOT / "scripts" / "audio_gen.py"])

    with open(ROOT / "build" / "timeline.json", encoding="utf-8") as f:
        tl = json.load(f)

    ids = [args.only] if args.only else [s["id"] for s in tl["scenes"]]
    for sid in ids:
        run([
            sys.executable, ROOT / "scripts" / "run_scene_render.py",
            "--scene-id", sid,
            "--quality", args.quality,
            "--engine", args.engine,
            "--output-dir", ROOT / "build" / "clips",
        ])

    run([
        sys.executable, ROOT / "scripts" / "merge_final.py",
        "--timeline", ROOT / "build" / "timeline.json",
        "--clips-dir", ROOT / "build" / "clips",
        "--output", ROOT / "build" / "Kisah_Restu_3D_Final.mp4",
    ])
    print("\nSELESAI! Video tersimpan di: build/Kisah_Restu_3D_Final.mp4")


if __name__ == "__main__":
    main()
