#!/usr/bin/env python3.11
"""Launcher and validator for the Movie Maker Multi-Issue Vite DI Screening Studio.

Serves either a multi-issue film library root (containing independent `<issue>/project.json`
folders) or a single issue folder via the lightweight Vite SPA (`studio/`).

Usage:
  python3.11 scripts/review.py /path/to/films --open
  python3.11 scripts/review.py /path/to/films/001-lvyinv --phase dailies --open
  python3.11 scripts/review.py /path/to/films --check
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

from validate_issue import discover_issue_dirs, validate_target

PHASES = ("script", "lookdev", "casting", "dailies", "mixing", "mastering")
STUDIO_DIR = Path(__file__).resolve().parents[1] / "studio"


def inspect_target(raw_path: str | Path, skip_media: bool = False) -> dict[str, Any]:
    target = Path(raw_path).expanduser().resolve()
    return validate_target(target, skip_media=skip_media, probe_media=not skip_media)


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
    target_path: str | Path,
    port: int,
    phase: str | None,
    should_open: bool,
    browser: str | None,
) -> int:
    resolved = Path(target_path).expanduser().resolve()
    if resolved.is_file() and resolved.name == "project.json":
        resolved = resolved.parent
    issues = discover_issue_dirs(resolved)
    if not issues:
        raise FileNotFoundError(f"No project.json found in {resolved} or its immediate subdirectories")

    if not (STUDIO_DIR / "package.json").is_file():
        raise FileNotFoundError(f"Vite studio directory not found at {STUDIO_DIR}")
    if not (STUDIO_DIR / "node_modules").is_dir():
        raise RuntimeError(
            f"Studio dependencies are not installed. Run `bun install` inside {STUDIO_DIR} first."
        )

    bun_bin = shutil.which("bun")
    if not bun_bin:
        raise RuntimeError("`bun` is required to launch the Vite DI screening studio.")

    chosen_port = find_free_port(port)
    env = os.environ.copy()
    env["MOVIE_LIBRARY"] = str(resolved)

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

    # Always land on the Cinema Lobby unless user explicitly passed --phase for a single issue
    if phase and len(issues) == 1:
        issue_data = json.loads((issues[0] / "project.json").read_text(encoding="utf-8"))
        issue_id = issue_data.get("id") or issues[0].name
        url = f"http://127.0.0.1:{chosen_port}/#/film/{issue_id}/{phase}"
    else:
        url = f"http://127.0.0.1:{chosen_port}/#/"

    health_url = f"http://127.0.0.1:{chosen_port}/api/health"
    if not wait_for_health(health_url):
        proc.terminate()
        raise RuntimeError("Timed out waiting for Vite DI screening studio to start.")

    print(f"DI Screening Studio live ({len(issues)} issue(s)): {url}", flush=True)
    if should_open:
        open_browser(url, browser)

    try:
        return proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
        return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch or validate the Movie Maker Multi-Issue Vite DI Studio")
    parser.add_argument("target", help="Film library root directory, single issue directory, or project.json")
    parser.add_argument("--phase", choices=PHASES, default=None, help="Jump directly to a phase (single issue only)")
    parser.add_argument("--port", type=int, default=5179, help="Preferred local port (default: 5179)")
    parser.add_argument("--open", action="store_true", help="Open the live screening studio in the browser")
    parser.add_argument("--browser", default="Google Chrome", help="Browser app name on macOS (default: Google Chrome)")
    parser.add_argument("--check", action="store_true", help="Validate JSON schema, isolation, and media offline")
    parser.add_argument("--skip-media", action="store_true", help="With --check, validate schema only without media files")
    args = parser.parse_args()

    if args.check:
        report = inspect_target(args.target, skip_media=args.skip_media)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        raise SystemExit(0 if report["ok"] else 1)

    code = serve_studio(args.target, args.port, args.phase, args.open, args.browser)
    raise SystemExit(code)


if __name__ == "__main__":
    main()
