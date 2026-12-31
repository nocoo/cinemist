#!/usr/bin/env python3.11
"""Scaffold a clean, self-contained Movie Maker issue folder with Schema v1.0 project.json.

Auto-assigns the next sequential issue number inside the films library directory and creates
strictly isolated subdirectories (`keyframes/`, `assets/`, `clips/`, `audio/`, `output/stems/`,
`production/`).

Usage:
  python3.11 scripts/init_issue.py /path/to/films --slug snow-bridge --title "雪桥" \\
    --english-title "SNOW BRIDGE" --duration "60s (1:00)" --aspect 16:9
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

from validate_issue import discover_issue_dirs, validate_issue

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,48}$")


def next_issue_number(library_root: Path) -> int:
    if not library_root.is_dir():
        return 1
    highest = 0
    for issue_dir in discover_issue_dirs(library_root):
        try:
            data = json.loads((issue_dir / "project.json").read_text(encoding="utf-8"))
            raw_num = str((data.get("issue") or {}).get("number") or "")
            if raw_num.isdigit():
                highest = max(highest, int(raw_num))
        except Exception:
            continue
        m = re.match(r"^(\d{2,3})[-_]", issue_dir.name)
        if m:
            highest = max(highest, int(m.group(1)))
    return highest + 1


def create_issue(
    library_root: Path,
    slug: str,
    title: str,
    english_title: str = "",
    logline: str = "",
    duration_target: str = "60s (1:00)",
    aspect: str = "16:9",
    fps: int = 24,
    mode: str = "semi-auto",
    dialogue_mode: str = "无对白 · 纯视听叙事",
    tags: list[str] | None = None,
    issue_number: int | None = None,
    date_str: str | None = None,
) -> Path:
    clean_slug = slug.strip().lower()
    if not SLUG_RE.match(clean_slug):
        raise ValueError(f"Invalid slug {slug!r}: use lowercase letters, digits, '-' or '_'")

    root = library_root.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)

    num = issue_number if issue_number is not None else next_issue_number(root)
    folder_id = f"{num:03d}-{clean_slug}"
    issue_dir = root / folder_id
    if issue_dir.exists():
        raise FileExistsError(f"Issue directory already exists: {issue_dir}")

    for sub in ("keyframes", "assets", "voices", "clips", "audio", "output/stems", "production"):
        (issue_dir / sub).mkdir(parents=True, exist_ok=True)

    has_voice = "无对白" not in dialogue_mode
    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "id": folder_id,
        "title": title.strip(),
        "english_title": english_title.strip().upper(),
        "issue": {
            "number": f"{num:02d}",
            "date": date_str or dt.date.today().isoformat(),
            "status": "preprod",
            "tags": tags or ["电影短片", f"{fps}FPS"],
        },
        "mode": mode,
        "logline": logline.strip() or f"《{title.strip()}》核心戏剧变化与视觉叙事梗概（待细化）。",
        "duration_target": duration_target,
        "aspect": aspect,
        "fps": fps,
        "dialogue_mode": dialogue_mode,
        "continuity": "Grounded photorealistic 35mm anamorphic live-action cinema, shallow depth of field, natural film grain.",
        "sound_design": "Original instrumental score with clean environmental foley and deliberate negative space.",
        "poster": "output/cover_3x4.jpg",
        "modules": {
            "storyboard_keyframes": True,
            "lookdev": True,
            "voice_casting": has_voice,
            "music_score": True,
            "theatrical_poster": True,
            "stems": True,
        },
        "models": {
            "image": "Nano Banana 3",
            "poster": "GPT Image",
            "video": "Gemini Omni 1.2 Flash",
            "speech": "Gemini 3.8 Flash TTS" if has_voice else "",
            "music": "Lyria 4",
        },
        "palette": [
            {"name": "主调冷色", "hex": "#1A2634"},
            {"name": "暖光点缀", "hex": "#E8A856"},
            {"name": "视觉焦点", "hex": "#2E8B57"},
        ],
        "hero_props": [],
        "assets": [],
        "cast": [],
        "shots": [
            {
                "id": "SHOT_01",
                "scene": "开场定调",
                "timecode": "0:00-0:06",
                "duration": 6,
                "mode": "i2v",
                "shot_size": "大远景",
                "camera": "缓慢推进 (Dolly In)",
                "action": "待编写开场画面内容与核心动作。",
                "lighting": "待定光影与冷暖反差。",
                "audio": "纯净环境底噪与开场器乐留白。",
                "refs": [],
                "trim_start": 0.05,
                "trim_end": 5.95,
                "xfade_after": 0.3,
            }
        ],
        "cut": {"stems": []},
        "delivery": {},
    }

    (issue_dir / "project.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    check = validate_issue(issue_dir, skip_media=True, probe_media=False)
    if not check["ok"]:
        raise RuntimeError(f"Generated starter project.json failed validation: {check['errors']}")
    return issue_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize a new isolated Movie Maker issue directory")
    parser.add_argument("library", type=Path, help="Multi-issue films library root directory")
    parser.add_argument("--slug", required=True, help="Lowercase ASCII slug (e.g. snow-bridge)")
    parser.add_argument("--title", required=True, help="Film title (Chinese or primary title)")
    parser.add_argument("--english-title", default="", help="Optional uppercase English title")
    parser.add_argument("--logline", default="", help="One-sentence story change and summary")
    parser.add_argument("--duration", default="60s (1:00)", help="Target duration string")
    parser.add_argument("--aspect", default="16:9", choices=["16:9", "9:16", "2.39:1", "4:3"])
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--mode", default="semi-auto", choices=["semi-auto", "auto"])
    parser.add_argument("--dialogue-mode", default="角色配音 + 旁白")
    parser.add_argument("--tag", action="append", default=[], help="Repeatable tag (e.g. --tag 科幻)")
    parser.add_argument("--number", type=int, default=None, help="Explicit issue number (auto-increments if omitted)")
    parser.add_argument("--date", default=None, help="Explicit YYYY-MM-DD date (defaults to today)")
    args = parser.parse_args()

    issue_dir = create_issue(
        library_root=args.library,
        slug=args.slug,
        title=args.title,
        english_title=args.english_title,
        logline=args.logline,
        duration_target=args.duration,
        aspect=args.aspect,
        fps=args.fps,
        mode=args.mode,
        dialogue_mode=args.dialogue_mode,
        tags=args.tag or None,
        issue_number=args.number,
        date_str=args.date,
    )
    print(
        json.dumps(
            {
                "ok": True,
                "issue_dir": str(issue_dir),
                "manifest": str(issue_dir / "project.json"),
                "next_steps": [
                    "1. Fill shots[], palette[], continuity, and sound_design in project.json (Stage 01A).",
                    f"2. Validate: python3.11 -B scripts/validate_issue.py {args.library}",
                    f"3. Launch DI Studio: python3.11 -B scripts/review.py {args.library} --open",
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
