#!/usr/bin/env python3.11
"""Extract the crisp final frame of a video clip for seamless cross-shot chaining."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


def probe_duration(path: Path) -> float:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(proc.stdout.strip())


def extract_last_frame(video_path: Path, out_jpg: Path, before_end_sec: float = 0.12) -> Path:
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")
    dur = probe_duration(video_path)
    ts = max(0.0, dur - max(0.04, before_end_sec))
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{ts:.3f}",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(out_jpg),
        ],
        check=True,
    )
    if not out_jpg.exists() or out_jpg.stat().st_size < 1000:
        raise RuntimeError(f"Failed to extract last frame from {video_path} at {ts:.2f}s")
    return out_jpg


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract exact last frame of a video clip")
    ap.add_argument("video", type=Path)
    ap.add_argument("-o", "--output", type=Path, required=True)
    ap.add_argument("--before-end", type=float, default=0.12)
    args = ap.parse_args()
    out = extract_last_frame(args.video.resolve(), args.output.resolve(), args.before_end)
    print(f"Extracted last frame -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
