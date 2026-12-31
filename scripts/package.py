#!/usr/bin/env python3.11
"""Packaging helpers for Movie Maker: QA contact sheets, 3:4 brush covers, and title end-cards."""

from __future__ import annotations

import argparse
import glob
import subprocess
import tempfile
from pathlib import Path


def run_cmd(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr}")


def probe_duration(video: Path) -> float:
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video),
        ],
        capture_output=True, text=True, check=True,
    )
    return float(proc.stdout.strip())


def build_qa_sheet(video: Path, output: Path, cols: int = 4, rows: int = 4, thumb_width: int = 480) -> Path:
    dur = probe_duration(video)
    step = max(0.5, dur / (cols * rows + 0.2))
    output.parent.mkdir(parents=True, exist_ok=True)
    run_cmd([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video),
        "-vf", f"fps=1/{step:.4f},scale={thumb_width}:-1,tile={cols}x{rows}",
        "-frames:v", "1",
        str(output),
    ])
    return output


def find_cjk_font(preferred: Path | None = None) -> tuple[Path | None, int]:
    candidates: list[tuple[Path, int]] = []
    if preferred and preferred.exists():
        candidates.append((preferred, 0))
    for p in sorted(glob.glob("/System/Library/AssetsV2/**/PingFang.ttc", recursive=True)):
        candidates.append((Path(p), 11))
    candidates.extend([
        (Path("/System/Library/Fonts/Supplemental/Songti.ttc"), 0),
        (Path("/System/Library/Fonts/Hiragino Sans GB.ttc"), 2),
        (Path("/System/Library/Fonts/STHeiti Medium.ttc"), 1),
        (Path("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"), 0),
        (Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"), 0),
    ])
    for path, idx in candidates:
        if path.exists():
            return path, idx
    return None, 0


def build_cover_3x4(
    source: Path,
    output: Path,
    title: str,
    subtitle: str = "",
    timestamp: float = 0.0,
    font_path: Path | None = None,
    accent_rgb: tuple[int, int, int] = (255, 214, 68),
) -> Path:
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont
    except ImportError as exc:
        raise RuntimeError("Install Pillow (`pip install pillow`) to render typography covers.") from exc

    with tempfile.TemporaryDirectory() as td:
        if source.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm"):
            frame_png = Path(td) / "frame.png"
            run_cmd([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{timestamp:.3f}", "-i", str(source),
                "-frames:v", "1", str(frame_png),
            ])
            img = Image.open(frame_png).convert("RGBA")
        else:
            img = Image.open(source).convert("RGBA")

        cw, ch = 1080, 1440
        fw, fh = img.size
        scale = max(cw / fw, ch / fh)
        nw, nh = int(round(fw * scale)), int(round(fh * scale))
        resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
        left, top = (nw - cw) // 2, (nh - ch) // 2
        bg = resized.crop((left, top, left + cw, top + ch))

        grad = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        for y in range(ch):
            yn = y / ch
            a = 0
            if yn > 0.48:
                a = int(min(230, ((yn - 0.48) / 0.52) ** 1.35 * 225))
            elif yn < 0.20:
                a = int(((0.20 - yn) / 0.20) * 90)
            if a:
                gd.line([(0, y), (cw, y)], fill=(0, 0, 0, a))
        bg = Image.alpha_composite(bg, grad)

        fp, fidx = find_cjk_font(font_path)
        f_big = ImageFont.truetype(str(fp), size=196, index=fidx) if fp else ImageFont.load_default()
        f_sub = ImageFont.truetype(str(fp), size=96, index=fidx) if fp else ImageFont.load_default()

        txt = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        dt, ds = ImageDraw.Draw(txt), ImageDraw.Draw(sh)

        b1 = dt.textbbox((0, 0), title, font=f_big)
        tx1, ty1 = (cw - (b1[2] - b1[0])) // 2, ch - 450
        ds.text((tx1 + 6, ty1 + 8), title, font=f_big, fill=(0, 0, 0, 240), stroke_width=14, stroke_fill=(0, 0, 0, 240))
        dt.text((tx1, ty1), title, font=f_big, fill=(*accent_rgb, 255), stroke_width=6, stroke_fill=(15, 15, 15, 255))

        if subtitle:
            b2 = dt.textbbox((0, 0), subtitle, font=f_sub)
            tx2, ty2 = (cw - (b2[2] - b2[0])) // 2, ch - 215
            ds.text((tx2 + 4, ty2 + 6), subtitle, font=f_sub, fill=(0, 0, 0, 240), stroke_width=10, stroke_fill=(0, 0, 0, 240))
            dt.text((tx2, ty2), subtitle, font=f_sub, fill=(246, 238, 214, 255), stroke_width=4, stroke_fill=(15, 15, 15, 255))

        out_img = Image.alpha_composite(Image.alpha_composite(bg, sh.filter(ImageFilter.GaussianBlur(radius=9))), txt).convert("RGB")
        output.parent.mkdir(parents=True, exist_ok=True)
        out_img.save(str(output), quality=95)
        return output


def main() -> int:
    ap = argparse.ArgumentParser(description="Movie Maker packaging helpers")
    sub = ap.add_subparsers(dest="cmd", required=True)

    qa = sub.add_parser("qa-sheet", help="Generate a multi-panel QA contact sheet from a video")
    qa.add_argument("video", type=Path)
    qa.add_argument("-o", "--output", type=Path, required=True)
    qa.add_argument("--cols", type=int, default=4)
    qa.add_argument("--rows", type=int, default=4)

    cv = sub.add_parser("cover", help="Render a 3:4 poster cover from a video frame or image")
    cv.add_argument("source", type=Path)
    cv.add_argument("-o", "--output", type=Path, required=True)
    cv.add_argument("--title", required=True)
    cv.add_argument("--subtitle", default="")
    cv.add_argument("--at", type=float, default=0.0, help="Timestamp in seconds if source is a video")
    cv.add_argument("--font", type=Path, default=None)

    args = ap.parse_args()
    if args.cmd == "qa-sheet":
        out = build_qa_sheet(args.video.resolve(), args.output.resolve(), args.cols, args.rows)
        print(f"QA contact sheet -> {out}")
    else:
        out = build_cover_3x4(args.source.resolve(), args.output.resolve(), args.title, args.subtitle, args.at, args.font)
        print(f"3:4 Cover -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
