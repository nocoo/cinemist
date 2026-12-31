#!/usr/bin/env python3.11
"""Launcher and manifest validator for the Movie Maker Vite DI Screening Console.

Replaces static per-stage HTML files with a single lightweight Vite SPA (`studio/`)
that dynamically loads `project.json`, streams local video/audio with HTTP Range support,
and hot-reloads whenever the manifest or media assets update on disk.

Usage:
  python3.11 scripts/review.py /path/to/film-dir --open
  python3.11 scripts/review.py /path/to/film-dir --phase dailies --port 5179
  python3.11 scripts/review.py /path/to/film-dir/project.json --check
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

PHASES = ("script", "lookdev", "dailies", "mixing", "mastering")
STUDIO_DIR = Path(__file__).resolve().parents[1] / "studio"


def resolve_project_dir(raw_path: str | Path) -> Path:
    path = Path(raw_path).expanduser().resolve()
    if path.is_file():
        return path.parent
    return path


def inspect_project(raw_path: str | Path) -> dict[str, Any]:
    project_dir = resolve_project_dir(raw_path)
    manifest = project_dir / "project.json"
    if not manifest.is_file():
        raise FileNotFoundError(f"project.json not found in {project_dir}")

    data = json.loads(manifest.read_text(encoding="utf-8"))
    assets = data.get("assets") or []
    shots = data.get("shots") or []
    cut = data.get("cut") or {}
    delivery = data.get("delivery") or {}

    def exists_rel(val: str | None) -> bool:
        if not val:
            return False
        p = Path(val)
        if not p.is_absolute():
            p = (project_dir / p).resolve()
        return p.is_file()

    asset_files = sum(1 for a in assets if exists_rel(a.get("file")))
    clip_files = sum(1 for s in shots if exists_rel(s.get("hd_clip") or s.get("clip")))
    stems = cut.get("stems") or []
    stem_files = sum(1 for st in stems if exists_rel(st.get("file")))
    has_cut_video = exists_rel(cut.get("video"))
    has_del_video = exists_rel(delivery.get("video") or cut.get("video"))

    availability = {
        "script": bool(shots or data.get("logline") or data.get("intent")),
        "lookdev": bool(assets or asset_files),
        "dailies": bool(clip_files or any(s.get("clip") or s.get("hd_clip") for s in shots)),
        "mixing": bool(
            has_cut_video or stem_files or exists_rel(cut.get("cover")) or exists_rel(cut.get("qa_sheet"))
        ),
        "mastering": bool(has_del_video or delivery.get("ledger") or has_cut_video),
    }

    return {
        "project_dir": str(project_dir),
        "title": data.get("title") or project_dir.name,
        "id": data.get("id") or project_dir.name,
        "counts": {
            "shots": len(shots),
            "clips_ready": clip_files,
            "assets": len(assets),
            "assets_ready": asset_files,
            "stems_ready": stem_files,
        },
        "availability": availability,
    }


def find_free_port(preferred: int = 5179) -> int:
    for port in range(preferred, preferred + 40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No free localhost TCP port found")


def wait_for_health(url: str, timeout: float = 15.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.15)
    return False


def open_browser(url: str, browser: str | None) -> None:
    if sys.platform == "darwin":
        cmd = ["open"]
        if browser:
            cmd += ["-a", browser]
        cmd.append(url)
        subprocess.run(cmd, check=False)
    elif shutil.which("xdg-open"):
        subprocess.run(["xdg-open", url], check=False)


def serve_studio(
    project_path: str | Path,
    port: int,
    phase: str,
    should_open: bool,
    browser: str | None,
) -> int:
    info = inspect_project(project_path)
    if not (STUDIO_DIR / "package.json").is_file():
        raise FileNotFoundError(f"Vite studio directory not found at {STUDIO_DIR}")
    if not (STUDIO_DIR / "node_modules").is_dir():
        raise RuntimeError(
            f"Studio dependencies are not installed. Run `bun install` inside {STUDIO_DIR} first."
        )

    bun_bin = shutil.which("bun")
    if not bun_bin:
        raise RuntimeError("`bun` is required to launch the Vite screening console.")

    chosen_port = find_free_port(port)
    env = os.environ.copy()
    env["MOVIE_PROJECT"] = info["project_dir"]

    cmd = [
        bun_bin,
        "run",
        "dev",
        "--",
        "--host",
        "127.0.0.1",
        "--port",
        str(chosen_port),
        "--strictPort",
    ]
    proc = subprocess.Popen(cmd, cwd=str(STUDIO_DIR), env=env)
    url = f"http://127.0.0.1:{chosen_port}/#{phase}"
    health_url = f"http://127.0.0.1:{chosen_port}/api/health"

    if not wait_for_health(health_url):
        proc.terminate()
        raise RuntimeError("Timed out waiting for Vite DI screening console to start.")

    print(f"DI Screening Console live: {url}", flush=True)
    if should_open:
        open_browser(url, browser)

    try:
        return proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
        return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch or validate the Movie Maker Vite DI Screening Console")
    parser.add_argument("project", help="Path to film project directory or project.json")
    parser.add_argument("--phase", choices=PHASES, default="script", help="Initial cinema production phase")
    parser.add_argument("--port", type=int, default=5179, help="Preferred local port (default: 5179)")
    parser.add_argument("--open", action="store_true", help="Open the live screening console in the browser")
    parser.add_argument("--browser", default="Google Chrome", help="Browser app name on macOS (default: Google Chrome)")
    parser.add_argument("--check", action="store_true", help="Validate project.json offline and print readiness JSON")
    args = parser.parse_args()

    if args.check:
        report = inspect_project(args.project)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    code = serve_studio(args.project, args.port, args.phase, args.open, args.browser)
    raise SystemExit(code)


if __name__ == "__main__":
    main()
