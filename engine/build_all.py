import argparse
from engine.build_audio import build_all_audio
from engine.build_video import render_video
from engine.qa_check import run_qa
import asyncio


def main():
    ap = argparse.ArgumentParser(description="Build lengkap Kisah Padil (Audio + QA + Video MP4)")
    ap.add_argument("--resolution", default="720x1280")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--format", default="png", choices=["png", "jpeg"])
    ap.add_argument("--audio-only", action="store_true")
    args = ap.parse_args()

    print("=== [1/3] BUILD AUDIO (7 SUARA + BGM + SFX) ===")
    asyncio.run(build_all_audio())

    print("=== [2/3] QA CHECK AUDIO & TIMELINE ===")
    run_qa(check_video=False)

    if args.audio_only:
        return

    print("=== [3/3] RENDER VIDEO MP4 & FINAL QA ===")
    render_video(args.resolution, args.fps, args.format)
    run_qa(check_video=True)
    print("=== SEMUA SELESAI ===")


if __name__ == "__main__":
    main()
