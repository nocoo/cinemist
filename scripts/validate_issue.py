#!/usr/bin/env python3.11
"""Schema, isolation, and media integrity validator for Movie Maker issues & film libraries.

Validates either a single issue folder (`project.json`) or a multi-issue library root
containing independent `<issue>/project.json` folders.

Usage:
  python3.11 scripts/validate_issue.py /path/to/films/001-lvyinv
  python3.11 scripts/validate_issue.py /path/to/films --json
  python3.11 scripts/validate_issue.py examples/lvyinv-90s --skip-media
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
EMAIL_RE = re.compile(r"[\w.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
SECRET_RE = re.compile(r"(AIza[0-9A-Za-z_-]{20,}|sk-[A-Za-z0-9]{20,})")
VALID_STATUSES = ("preprod", "lookdev", "casting", "dailies", "mixing", "mastered")
STATUS_RANK = {name: idx for idx, name in enumerate(VALID_STATUSES)}


def ffprobe_info(path: Path) -> dict[str, Any] | None:
    if not shutil.which("ffprobe"):
        return None
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return {"error": proc.stderr.strip() or f"ffprobe exit {proc.returncode}"}
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return {"error": f"invalid ffprobe json: {exc}"}


def parse_fps(raw: str | None) -> float | None:
    if not raw or raw == "0/0":
        return None
    if "/" in raw:
        num, den = raw.split("/", 1)
        try:
            d = float(den)
            return float(num) / d if d else None
        except ValueError:
            return None
    try:
        return float(raw)
    except ValueError:
        return None


def check_isolated_path(
    raw_path: Any,
    issue_dir: Path,
    field: str,
    errors: list[str],
) -> Path | None:
    if not isinstance(raw_path, str) or not raw_path.strip():
        return None
    text = raw_path.strip()
    if text.startswith("/") or text.startswith("~") or "\\" in text:
        errors.append(f"{field}: must be a clean relative POSIX path inside this issue folder (got {text!r})")
        return None
    parts = Path(text).parts
    if ".." in parts:
        errors.append(f"{field}: path traversal ('..') forbidden; resources must stay isolated ({text!r})")
        return None
    real_root = issue_dir.resolve()
    resolved = (real_root / text).resolve()
    if resolved != real_root and real_root not in resolved.parents:
        errors.append(f"{field}: resolved path escapes issue folder ({text!r})")
        return None
    return resolved


def discover_issue_dirs(target: Path) -> list[Path]:
    resolved = target.expanduser().resolve()
    if resolved.is_file() and resolved.name == "project.json":
        return [resolved.parent]
    if (resolved / "project.json").is_file():
        return [resolved]
    if not resolved.is_dir():
        raise FileNotFoundError(f"Path not found: {resolved}")
    found = sorted(
        child
        for child in resolved.iterdir()
        if child.is_dir() and not child.name.startswith(".") and (child / "project.json").is_file()
    )
    return found


def validate_issue(issue_dir: Path, skip_media: bool = False, probe_media: bool = True) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    media_stats = {
        "assets_total": 0,
        "assets_present": 0,
        "keyframes_total": 0,
        "keyframes_present": 0,
        "cast_total": 0,
        "voices_present": 0,
        "clips_total": 0,
        "clips_present": 0,
        "stems_total": 0,
        "stems_present": 0,
        "poster_ok": False,
        "master_ok": False,
    }

    manifest_path = issue_dir / "project.json"
    if not manifest_path.is_file():
        return {
            "issue_dir": str(issue_dir),
            "ok": False,
            "errors": [f"Missing project.json in {issue_dir}"],
            "warnings": [],
            "media": media_stats,
        }

    raw_text = manifest_path.read_text(encoding="utf-8")
    if EMAIL_RE.search(raw_text):
        errors.append("project.json contains an email address; strip personal account identifiers")
    if "/Users/" in raw_text or "/home/" in raw_text:
        errors.append("project.json contains a host absolute path (/Users/ or /home/); use relative paths")
    if SECRET_RE.search(raw_text):
        errors.append("project.json appears to contain an API key or secret token")

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        return {
            "issue_dir": str(issue_dir),
            "ok": False,
            "errors": [f"Invalid JSON syntax: {exc}"],
            "warnings": [],
            "media": media_stats,
        }

    if not isinstance(data, dict):
        return {
            "issue_dir": str(issue_dir),
            "ok": False,
            "errors": ["project.json root must be a JSON object"],
            "warnings": [],
            "media": media_stats,
        }

    # 1. Core metadata & issue envelope
    if data.get("schema_version") != "1.0":
        errors.append("schema_version: expected '1.0'")

    issue_id = data.get("id")
    if not isinstance(issue_id, str) or not SLUG_RE.match(issue_id):
        errors.append(f"id: expected lowercase slug matching {SLUG_RE.pattern!r} (got {issue_id!r})")

    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("title: required non-empty string")

    issue_meta = data.get("issue")
    status = "preprod"
    if not isinstance(issue_meta, dict):
        errors.append("issue: required object with {number, date, status}")
    else:
        num = issue_meta.get("number")
        if not isinstance(num, str) or not num.strip():
            errors.append("issue.number: required string (e.g. '01')")
        dt = issue_meta.get("date")
        if not isinstance(dt, str) or not DATE_RE.match(dt):
            errors.append(f"issue.date: expected YYYY-MM-DD (got {dt!r})")
        st = issue_meta.get("status")
        if st not in VALID_STATUSES:
            errors.append(f"issue.status: must be one of {', '.join(VALID_STATUSES)} (got {st!r})")
        else:
            status = st

    if not (isinstance(data.get("logline"), str) and data["logline"].strip()):
        errors.append("logline: required non-empty story summary")
    if not (isinstance(data.get("aspect"), str) and data["aspect"].strip()):
        errors.append("aspect: required string (e.g. '16:9')")
    if not (isinstance(data.get("duration_target"), str) and data["duration_target"].strip()):
        warnings.append("duration_target: recommended (e.g. '90s (1:30)')")
    if not isinstance(data.get("models"), dict) or not data["models"]:
        warnings.append("models: recommended mapping of image/video/music/tts models")

    palette = data.get("palette")
    if not isinstance(palette, list) or not palette:
        errors.append("palette: required non-empty array of {name, hex}")
    else:
        for idx, swatch in enumerate(palette):
            if not isinstance(swatch, dict):
                errors.append(f"palette[{idx}]: must be an object")
                continue
            if not swatch.get("name"):
                errors.append(f"palette[{idx}].name: required")
            hx = swatch.get("hex", "")
            if not isinstance(hx, str) or not HEX_RE.match(hx):
                errors.append(f"palette[{idx}].hex: invalid #RRGGBB color ({hx!r})")

    rank = STATUS_RANK[status]

    # 2. Assets (Lookdev plates & keyframes)
    assets = data.get("assets")
    asset_ids: set[str] = set()
    if assets is None:
        assets = []
    if not isinstance(assets, list):
        errors.append("assets: must be an array")
        assets = []
    media_stats["assets_total"] = len(assets)

    for idx, asset in enumerate(assets):
        if not isinstance(asset, dict):
            errors.append(f"assets[{idx}]: must be an object")
            continue
        aid = asset.get("id")
        if not isinstance(aid, str) or not aid.strip():
            errors.append(f"assets[{idx}].id: required string")
            continue
        if aid in asset_ids:
            errors.append(f"assets[{idx}].id: duplicate asset id {aid!r}")
        asset_ids.add(aid)

        p = check_isolated_path(asset.get("file"), issue_dir, f"assets[{aid}].file", errors)
        if not skip_media and p is not None:
            if p.is_file() and p.stat().st_size > 0:
                media_stats["assets_present"] += 1
                if probe_media:
                    info = ffprobe_info(p)
                    if info and "error" in info:
                        errors.append(f"assets[{aid}]: unreadable image ({info['error']})")
            elif rank >= STATUS_RANK["lookdev"]:
                errors.append(f"assets[{aid}]: missing media file {asset.get('file')!r}")

    for asset in assets:
        if not isinstance(asset, dict):
            continue
        aid = asset.get("id", "?")
        for ref in asset.get("refs") or []:
            if ref not in asset_ids:
                errors.append(f"assets[{aid}].refs: unknown asset reference {ref!r}")

    # 2B. Voice Casting (optional on silent films, validated when cast[] is populated)
    cast = data.get("cast")
    cast_ids: set[str] = set()
    if cast is None:
        cast = []
    if not isinstance(cast, list):
        errors.append("cast: must be an array")
        cast = []
    media_stats["cast_total"] = len(cast)
    for idx, member in enumerate(cast):
        if not isinstance(member, dict):
            errors.append(f"cast[{idx}]: must be an object")
            continue
        cid = member.get("id")
        if not isinstance(cid, str) or not cid.strip():
            errors.append(f"cast[{idx}].id: required string")
            continue
        if cid in cast_ids:
            errors.append(f"cast[{idx}].id: duplicate voice cast id {cid!r}")
        cast_ids.add(cid)
        if not (isinstance(member.get("character"), str) and member["character"].strip()):
            errors.append(f"cast[{cid}].character: required character name")
        avatar_id = member.get("avatar_asset")
        if avatar_id and asset_ids and avatar_id not in asset_ids:
            errors.append(f"cast[{cid}].avatar_asset: unknown asset reference {avatar_id!r}")
        vp = check_isolated_path(member.get("sample_audio"), issue_dir, f"cast[{cid}].sample_audio", errors)
        if not skip_media and vp is not None:
            if vp.is_file() and vp.stat().st_size > 0:
                media_stats["voices_present"] += 1
                if probe_media:
                    info = ffprobe_info(vp)
                    if info and "error" in info:
                        errors.append(f"cast[{cid}].sample_audio: unreadable audio ({info['error']})")
                    elif info:
                        astreams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
                        if not astreams:
                            errors.append(f"cast[{cid}].sample_audio: missing audio stream")
            elif rank >= STATUS_RANK["casting"]:
                errors.append(f"cast[{cid}].sample_audio: missing audition audio {member.get('sample_audio')!r}")

    # 3. Shots (Script & Dailies)
    shots = data.get("shots")
    shot_ids: set[str] = set()
    if not isinstance(shots, list) or not shots:
        errors.append("shots: required non-empty array")
        shots = []
    media_stats["clips_total"] = len(shots)
    media_stats["keyframes_total"] = len(shots)

    for idx, shot in enumerate(shots):
        if not isinstance(shot, dict):
            errors.append(f"shots[{idx}]: must be an object")
            continue
        sid = shot.get("id")
        if not isinstance(sid, str) or not sid.strip():
            errors.append(f"shots[{idx}].id: required string")
            continue
        if sid in shot_ids:
            errors.append(f"shots[{idx}].id: duplicate shot id {sid!r}")
        shot_ids.add(sid)

        dur = shot.get("duration")
        if not isinstance(dur, (int, float)) or dur <= 0:
            errors.append(f"shots[{sid}].duration: must be a positive number")
        if not (isinstance(shot.get("action"), str) and shot["action"].strip()):
            errors.append(f"shots[{sid}].action: required non-empty description")

        for ref in shot.get("refs") or []:
            if asset_ids and ref not in asset_ids:
                errors.append(f"shots[{sid}].refs: unknown asset reference {ref!r}")

        kf_rel = shot.get("keyframe")
        kfp = check_isolated_path(kf_rel, issue_dir, f"shots[{sid}].keyframe", errors)
        if not skip_media:
            if kfp is not None and kfp.is_file() and kfp.stat().st_size > 0:
                media_stats["keyframes_present"] += 1
                if probe_media:
                    info = ffprobe_info(kfp)
                    if info and "error" in info:
                        errors.append(f"shots[{sid}].keyframe: unreadable image ({info['error']})")
            elif kfp is not None:
                errors.append(f"shots[{sid}].keyframe: missing keyframe file {kf_rel!r}")
            elif rank >= STATUS_RANK["mastered"]:
                warnings.append(f"shots[{sid}].keyframe: recommended storyboard keyframe image")

        clip_field = "hd_clip" if shot.get("hd_clip") else "clip"
        p = check_isolated_path(shot.get(clip_field), issue_dir, f"shots[{sid}].{clip_field}", errors)
        if not skip_media and p is not None:
            if p.is_file() and p.stat().st_size > 0:
                media_stats["clips_present"] += 1
                if probe_media:
                    info = ffprobe_info(p)
                    if info and "error" in info:
                        errors.append(f"shots[{sid}]: unreadable video ({info['error']})")
                    elif info:
                        vstreams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
                        if not vstreams:
                            errors.append(f"shots[{sid}]: clip has no video stream")
            elif rank >= STATUS_RANK["dailies"]:
                errors.append(f"shots[{sid}]: missing clip file {shot.get(clip_field)!r}")

    # 4. Poster (Theatrical 3:4 key art)
    cut = data.get("cut") if isinstance(data.get("cut"), dict) else {}
    delivery = data.get("delivery") if isinstance(data.get("delivery"), dict) else {}
    poster_rel = data.get("poster") or delivery.get("cover") or cut.get("cover")
    poster_path = check_isolated_path(poster_rel, issue_dir, "poster", errors)
    if not poster_rel:
        warnings.append("poster: recommended 3:4 vertical theatrical poster path (e.g. 'output/cover_3x4.jpg')")
    elif not skip_media and poster_path is not None:
        if poster_path.is_file() and poster_path.stat().st_size > 0:
            media_stats["poster_ok"] = True
            if probe_media:
                info = ffprobe_info(poster_path)
                if info and "error" in info:
                    errors.append(f"poster: unreadable image ({info['error']})")
                elif info:
                    vs = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
                    if vs:
                        w = int(vs[0].get("width") or 0)
                        h = int(vs[0].get("height") or 0)
                        if w and h:
                            ratio = w / h
                            if not (0.65 <= ratio <= 0.85):
                                warnings.append(
                                    f"poster: expected 3:4 vertical aspect (~0.75), got {w}x{h} ({ratio:.2f})"
                                )
                            if w < 720:
                                warnings.append(f"poster: width {w}px is below theatrical poster floor (720px+)")
        elif rank >= STATUS_RANK["mixing"]:
            errors.append(f"poster: missing poster file {poster_rel!r}")

    # 5. Cut, Stems & Mastering Delivery
    master_rel = delivery.get("video") or cut.get("video")
    master_path = check_isolated_path(master_rel, issue_dir, "cut/delivery.video", errors)
    if not skip_media and master_path is not None:
        if master_path.is_file() and master_path.stat().st_size > 0:
            media_stats["master_ok"] = True
            if probe_media:
                info = ffprobe_info(master_path)
                if info and "error" in info:
                    errors.append(f"master video: unreadable ({info['error']})")
                elif info:
                    vs = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
                    if not vs:
                        errors.append("master video: missing video stream")
                    else:
                        fps = parse_fps(vs[0].get("r_frame_rate"))
                        if fps is not None and abs(fps - 24.0) > 0.5:
                            warnings.append(f"master video: expected 24fps cinema cadence, got {fps:.2f}fps")
        elif rank >= STATUS_RANK["mixing"]:
            errors.append(f"master video: missing file {master_rel!r}")

    qa_rel = delivery.get("qa_sheet") or cut.get("qa_sheet")
    qa_path = check_isolated_path(qa_rel, issue_dir, "cut/delivery.qa_sheet", errors)
    if not skip_media and qa_path is not None and not (qa_path.is_file() and qa_path.stat().st_size > 0):
        if rank >= STATUS_RANK["mixing"]:
            errors.append(f"qa_sheet: missing file {qa_rel!r}")

    stems = cut.get("stems") if isinstance(cut.get("stems"), list) else []
    stem_ids: set[str] = set()
    media_stats["stems_total"] = len(stems)
    for idx, stem in enumerate(stems):
        if not isinstance(stem, dict):
            errors.append(f"cut.stems[{idx}]: must be an object")
            continue
        stid = stem.get("id")
        if not isinstance(stid, str) or not stid.strip():
            errors.append(f"cut.stems[{idx}].id: required")
            continue
        if stid in stem_ids:
            errors.append(f"cut.stems[{idx}].id: duplicate stem id {stid!r}")
        stem_ids.add(stid)
        sp = check_isolated_path(stem.get("file"), issue_dir, f"cut.stems[{stid}].file", errors)
        if not skip_media and sp is not None:
            if sp.is_file() and sp.stat().st_size > 0:
                media_stats["stems_present"] += 1
                if probe_media:
                    info = ffprobe_info(sp)
                    if info and "error" in info:
                        errors.append(f"cut.stems[{stid}]: unreadable audio ({info['error']})")
                    elif info:
                        astreams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
                        if not astreams:
                            errors.append(f"cut.stems[{stid}]: missing audio stream")
            elif rank >= STATUS_RANK["mixing"]:
                errors.append(f"cut.stems[{stid}]: missing stem file {stem.get('file')!r}")

    return {
        "issue_dir": str(issue_dir),
        "id": issue_id,
        "issue_number": issue_meta.get("number") if isinstance(issue_meta, dict) else None,
        "date": issue_meta.get("date") if isinstance(issue_meta, dict) else None,
        "status": status,
        "title": title,
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "media": media_stats,
    }


def validate_target(target: Path, skip_media: bool = False, probe_media: bool = True) -> dict[str, Any]:
    issue_dirs = discover_issue_dirs(target)
    if not issue_dirs:
        return {
            "target": str(target.expanduser().resolve()),
            "ok": False,
            "issues": [],
            "errors": [f"No project.json found in {target} or its immediate subdirectories"],
        }

    results = [validate_issue(d, skip_media=skip_media, probe_media=probe_media) for d in issue_dirs]
    library_errors: list[str] = []

    seen_ids: dict[str, str] = {}
    seen_nums: dict[str, str] = {}
    for res in results:
        iid = res.get("id")
        if iid:
            if iid in seen_ids:
                library_errors.append(f"Duplicate issue id {iid!r} in {seen_ids[iid]} and {res['issue_dir']}")
            seen_ids[iid] = res["issue_dir"]
        inum = res.get("issue_number")
        if inum:
            if inum in seen_nums:
                library_errors.append(
                    f"Duplicate issue.number {inum!r} in {seen_nums[inum]} and {res['issue_dir']}"
                )
            seen_nums[inum] = res["issue_dir"]

    all_ok = len(library_errors) == 0 and all(r["ok"] for r in results)
    return {
        "target": str(target.expanduser().resolve()),
        "ok": all_ok,
        "issue_count": len(results),
        "errors": library_errors,
        "issues": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate Movie Maker issue project.json schema, isolation, and media")
    parser.add_argument("target", help="Issue directory, project.json path, or multi-issue films library directory")
    parser.add_argument("--skip-media", action="store_true", help="Validate JSON schema and paths only (no disk media check)")
    parser.add_argument("--no-probe", action="store_true", help="Check file existence without invoking ffprobe")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit full machine-readable JSON report")
    args = parser.parse_args()

    report = validate_target(Path(args.target), skip_media=args.skip_media, probe_media=not args.no_probe)
    if args.as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for err in report["errors"]:
            print(f"[LIBRARY ERROR] {err}")
        for item in report["issues"]:
            badge = "PASS" if item["ok"] else "FAIL"
            m = item["media"]
            print(
                f"[{badge}] #{item.get('issue_number') or '??'} {item.get('title') or item['issue_dir']} "
                f"({item.get('id')}, {item.get('date')}, status={item.get('status')}) — "
                f"keyframes {m['keyframes_present']}/{m['keyframes_total']}, "
                f"assets {m['assets_present']}/{m['assets_total']}, "
                f"voices {m['voices_present']}/{m['cast_total']}, "
                f"clips {m['clips_present']}/{m['clips_total']}, "
                f"stems {m['stems_present']}/{m['stems_total']}, "
                f"poster={'OK' if m['poster_ok'] else '—'}, master={'OK' if m['master_ok'] else '—'}"
            )
            for err in item["errors"]:
                print(f"  ERROR: {err}")
            for warn in item["warnings"]:
                print(f"  WARN:  {warn}")

    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
