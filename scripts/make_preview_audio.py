#!/usr/bin/env python3
"""Pintasan untuk menguji mastering audio & .srt saja tanpa merender video."""
import subprocess
import sys

cmd = [sys.executable, "scripts/prepare_audio.py", "--config", "config/project.json", "--out-dir", "build"]
raise SystemExit(subprocess.call(cmd))
