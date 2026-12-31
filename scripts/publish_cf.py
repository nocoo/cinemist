#!/usr/bin/env python3.11
"""Smart Cloudflare R2 + Workers publisher for Movie Maker DI Screening Studio.

Automatically classifies every file in a multi-issue film library:
  - Heavy media actually referenced by each issue's project.json -> Cloudflare R2
  - Pre-compiled /api/catalog.json + /api/issues/<id>.json (with CDN URLs) + SPA -> Cloudflare Worker
  - Local-only intermediates (production/, raw audio/, lossless poster master, unreferenced takes) -> Excluded

Zero D1 database required. Uses the studio's pinned `cf` CLI (`studio/node_modules/.bin/cf`)
for R2 uploads, Build Output v1 compilation, and prebuilt Worker deployment.

Usage:
  python3.11 scripts/publish_cf.py /path/to/films --dry-run
  python3.11 scripts/publish_cf.py /path/to/films --bucket my-bucket --cdn-base https://cdn.example.com --domain studio.example.com
"""

from __future__ import annotations

import argparse
import concurrent.futures
import copy
import functools
import hashlib
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

from validate_issue import check_isolated_path, discover_issue_dirs, validate_target

STUDIO_DIR = Path(__file__).resolve().parents[1] / "studio"
CONFIG_FILENAME = ".cf-publish.json"
STATE_FILENAME = ".publish-state.json"
MAX_R2_SINGLE_PUT_BYTES = 300 * 1024 * 1024  # cf r2 objects put ceiling (300 MB)

MIME_OVERRIDES: dict[str, str] = {
    ".aac": "audio/aac",
    ".gif": "image/gif",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".json": "application/json; charset=utf-8",
    ".m4a": "audio/mp4",
    ".mov": "video/quicktime",
    ".mp3": "audio/mpeg",
    ".mp4": "video/mp4",
    ".ogg": "audio/ogg",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".wav": "audio/wav",
    ".webm": "video/webm",
    ".webp": "image/webp",
}

LOCAL_ONLY_TOP_DIRS = {"production", "audio", "__pycache__", ".git"}
LOCAL_ONLY_FILENAMES = {".DS_Store", "Thumbs.db", ".cf-publish.json", ".publish-state.json"}


@dataclass
class R2MediaItem:
    issue_id: str
    rel_path: str
    abs_path: str
    r2_key: str
    cdn_url: str
    content_type: str
    size_bytes: int
    sha256: str
    category: str
    action: str = "upload"  # "upload" | "skip"


@dataclass
class ExcludedFileItem:
    issue_id: str
    rel_path: str
    size_bytes: int
    reason: str


@dataclass
class PublishPlan:
    library_root: str
    library_name: str
    worker_name: str
    domain: str
    r2_bucket: str
    cdn_base: str
    r2_prefix: str
    issues_count: int
    r2_items: list[R2MediaItem]
    excluded_items: list[ExcludedFileItem]
    catalog_payload: dict[str, Any]
    issue_payloads: dict[str, dict[str, Any]]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def guess_mime(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in MIME_OVERRIDES:
        return MIME_OVERRIDES[ext]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


def categorize_rel_path(rel_posix: str) -> str:
    top = rel_posix.split("/", 1)[0]
    if top in {"keyframes", "assets", "voices", "clips"}:
        return top
    if rel_posix.startswith("output/stems/"):
        return "stems"
    if top == "output":
        return "output"
    return "media"


def encode_rel_posix(rel_posix: str) -> str:
    return "/".join(quote(part, safe="") for part in rel_posix.split("/"))


def format_bytes(num_bytes: int) -> str:
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024.0 or unit == "GB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024.0
    return f"{num_bytes} B"


def load_local_config(library_root: Path) -> dict[str, Any]:
    cfg_path = library_root / CONFIG_FILENAME
    if not cfg_path.is_file():
        return {}
    return json.loads(cfg_path.read_text(encoding="utf-8"))


def load_publish_state(library_root: Path) -> dict[str, Any]:
    state_path = library_root / STATE_FILENAME
    if not state_path.is_file():
        return {"version": 1, "buckets": {}}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("buckets"), dict):
            return data
    except json.JSONDecodeError:
        pass
    return {"version": 1, "buckets": {}}


def save_publish_state(library_root: Path, state: dict[str, Any]) -> None:
    state_path = library_root / STATE_FILENAME
    tmp_path = library_root / f"{STATE_FILENAME}.tmp"
    tmp_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(state_path)


def _resolve_issue_media(
    issue_dir: Path,
    issue_id: str,
    raw_path: Any,
    cdn_base: str,
    r2_prefix: str,
    collected: dict[str, R2MediaItem],
) -> tuple[str, bool]:
    if not isinstance(raw_path, str) or not raw_path.strip():
        return "", False
    errs: list[str] = []
    resolved = check_isolated_path(raw_path, issue_dir, "media", errs)
    if errs or resolved is None or not resolved.is_file():
        return "", False

    real_root = issue_dir.resolve()
    rel_posix = resolved.relative_to(real_root).as_posix()

    if rel_posix in collected:
        return collected[rel_posix].cdn_url, True

    digest = sha256_file(resolved)
    size_bytes = resolved.stat().st_size
    if size_bytes > MAX_R2_SINGLE_PUT_BYTES:
        raise ValueError(
            f"File exceeds cf r2 objects put 300 MB limit ({format_bytes(size_bytes)}): {issue_id}/{rel_posix}"
        )

    prefix_clean = r2_prefix.strip("/")
    r2_key = f"{prefix_clean}/{issue_id}/{rel_posix}" if prefix_clean else f"{issue_id}/{rel_posix}"
    encoded_key = encode_rel_posix(r2_key)
    base_clean = cdn_base.rstrip("/")
    cdn_url = f"{base_clean}/{encoded_key}?v={digest[:8]}"

    collected[rel_posix] = R2MediaItem(
        issue_id=issue_id,
        rel_path=rel_posix,
        abs_path=str(resolved),
        r2_key=r2_key,
        cdn_url=cdn_url,
        content_type=guess_mime(resolved),
        size_bytes=size_bytes,
        sha256=digest,
        category=categorize_rel_path(rel_posix),
    )
    return cdn_url, True


def _exclude_reason(rel_posix: str) -> str:
    name = Path(rel_posix).name
    top = rel_posix.split("/", 1)[0]
    if rel_posix == "project.json":
        return "compiled into Worker /api/issues/<id>.json"
    if name in LOCAL_ONLY_FILENAMES or name.endswith(".pyc") or "__pycache__" in rel_posix.split("/"):
        return "OS or cache artifact"
    if top == "production":
        return "local-only production scripts & configs"
    if top == "audio":
        return "local-only raw unmixed audio source"
    if name == "poster_3x4_master.png":
        return "local-only lossless C2PA poster master (site uses cover_3x4.jpg)"
    return "unreferenced local archive / take"


def classify_library(
    library_root: Path,
    *,
    worker_name: str,
    domain: str,
    r2_bucket: str,
    cdn_base: str,
    r2_prefix: str = "films",
    force_r2: bool = False,
) -> PublishPlan:
    resolved_root = library_root.expanduser().resolve()
    issue_dirs = discover_issue_dirs(resolved_root)
    if not issue_dirs:
        raise FileNotFoundError(f"No project.json found in {resolved_root} or its immediate subdirectories")

    state = load_publish_state(resolved_root)
    bucket_state: dict[str, dict[str, Any]] = state.get("buckets", {}).get(r2_bucket, {})

    all_r2: list[R2MediaItem] = []
    all_excluded: list[ExcludedFileItem] = []
    summaries: list[dict[str, Any]] = []
    issue_payloads: dict[str, dict[str, Any]] = {}
    latest_mtime = 0

    for issue_dir in issue_dirs:
        manifest_path = issue_dir / "project.json"
        mtime = int(manifest_path.stat().st_mtime * 1000)
        if mtime > latest_mtime:
            latest_mtime = mtime

        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        dir_name = issue_dir.name
        issue_id = (raw.get("id") or dir_name).strip() if isinstance(raw.get("id"), str) else dir_name
        data = copy.deepcopy(raw)
        data["id"] = issue_id

        collected: dict[str, R2MediaItem] = {}

        def resolve(path_val: Any) -> tuple[str, bool]:
            return _resolve_issue_media(issue_dir, issue_id, path_val, cdn_base, r2_prefix, collected)

        assets = data.get("assets") if isinstance(data.get("assets"), list) else []
        asset_url_map: dict[str, str] = {}
        assets_ready = 0
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            url, exists = resolve(asset.get("file"))
            asset["src"] = url
            asset["file_exists"] = exists
            if exists:
                assets_ready += 1
            if isinstance(asset.get("id"), str) and url:
                asset_url_map[asset["id"]] = url

        cast = data.get("cast") if isinstance(data.get("cast"), list) else []
        voices_ready = 0
        for member in cast:
            if not isinstance(member, dict):
                continue
            url, exists = resolve(member.get("sample_audio"))
            member["sample_audio_src"] = url
            member["audio_exists"] = exists
            if exists:
                voices_ready += 1
            av_id = member.get("avatar_asset") if isinstance(member.get("avatar_asset"), str) else ""
            member["avatar_src"] = asset_url_map.get(av_id, "") if av_id else ""

        shots = data.get("shots") if isinstance(data.get("shots"), list) else []
        clips_ready = 0
        keyframes_ready = 0
        for shot in shots:
            if not isinstance(shot, dict):
                continue
            clip_url, clip_ok = resolve(shot.get("clip"))
            hd_url, hd_ok = resolve(shot.get("hd_clip"))
            kf_url, kf_ok = resolve(shot.get("keyframe"))
            shot["clip_src"] = clip_url
            shot["hd_src"] = hd_url
            shot["keyframe_src"] = kf_url
            if clip_ok or hd_ok:
                clips_ready += 1
            if kf_ok:
                keyframes_ready += 1
            refs = shot.get("refs") if isinstance(shot.get("refs"), list) else []
            shot["ref_previews"] = [
                {"id": ref_id, "src": asset_url_map[ref_id]}
                for ref_id in refs
                if isinstance(ref_id, str) and ref_id in asset_url_map
            ]

        cut = data.get("cut") if isinstance(data.get("cut"), dict) else {}
        cut_video_url, cut_video_ok = resolve(cut.get("video"))
        cut_cover_url, cut_cover_ok = resolve(cut.get("cover") or raw.get("poster"))
        cut_qa_url, cut_qa_ok = resolve(cut.get("qa_sheet"))
        cut["video_src"] = cut_video_url
        cut["cover_src"] = cut_cover_url
        cut["qa_sheet_src"] = cut_qa_url

        stems = cut.get("stems") if isinstance(cut.get("stems"), list) else []
        stems_ready = 0
        for stem in stems:
            if not isinstance(stem, dict):
                continue
            s_url, s_ok = resolve(stem.get("file"))
            stem["src"] = s_url
            stem["file_exists"] = s_ok
            if s_ok:
                stems_ready += 1
        data["cut"] = cut

        delivery = data.get("delivery") if isinstance(data.get("delivery"), dict) else {}
        del_video_url, del_video_ok = resolve(delivery.get("video") or cut.get("video"))
        del_cover_url, _ = resolve(delivery.get("cover") or raw.get("poster") or cut.get("cover"))
        del_qa_url, _ = resolve(delivery.get("qa_sheet") or cut.get("qa_sheet"))
        delivery["video_src"] = del_video_url
        delivery["cover_src"] = del_cover_url
        delivery["qa_sheet_src"] = del_qa_url
        data["delivery"] = delivery

        poster_url, _ = resolve(raw.get("poster") or delivery.get("cover") or cut.get("cover"))
        data["poster_src"] = poster_url

        availability = {
            "script": len(shots) > 0 or bool(data.get("logline") or data.get("intent")),
            "lookdev": len(assets) > 0 or assets_ready > 0,
            "casting": len(cast) > 0 or voices_ready > 0,
            "dailies": clips_ready > 0 or any(bool(s.get("clip") or s.get("hd_clip")) for s in shots if isinstance(s, dict)),
            "mixing": cut_video_ok or stems_ready > 0 or cut_cover_ok or cut_qa_ok,
            "mastering": del_video_ok or bool(delivery.get("ledger")) or cut_video_ok,
        }

        issue_meta = raw.get("issue") if isinstance(raw.get("issue"), dict) else {}
        specs = delivery.get("specs") if isinstance(delivery.get("specs"), dict) else (
            cut.get("specs") if isinstance(cut.get("specs"), dict) else {}
        )
        ledger = delivery.get("ledger") if isinstance(delivery.get("ledger"), dict) else {}

        summary = {
            "id": issue_id,
            "dirName": dir_name,
            "issueNumber": issue_meta.get("number") or "01",
            "date": issue_meta.get("date") or "",
            "status": issue_meta.get("status") or ("mastered" if del_video_ok else "preprod"),
            "tags": issue_meta.get("tags") if isinstance(issue_meta.get("tags"), list) else [],
            "title": raw.get("title") or dir_name,
            "englishTitle": raw.get("english_title") or "",
            "logline": raw.get("logline") or raw.get("intent") or "",
            "durationTarget": raw.get("duration_target") or "—",
            "aspect": raw.get("aspect") or "16:9",
            "fps": raw.get("fps") if isinstance(raw.get("fps"), (int, float)) else 24,
            "dialogueMode": raw.get("dialogue_mode") or "",
            "posterUrl": poster_url,
            "models": raw.get("models") if isinstance(raw.get("models"), dict) else {},
            "palette": raw.get("palette") if isinstance(raw.get("palette"), list) else [],
            "specs": specs,
            "ledger": ledger,
            "counts": {
                "shots": len(shots),
                "keyframesReady": keyframes_ready,
                "clipsReady": clips_ready,
                "assets": len(assets),
                "assetsReady": assets_ready,
                "cast": len(cast),
                "voicesReady": voices_ready,
                "stemsReady": stems_ready,
            },
            "availability": availability,
            "updatedAt": mtime,
        }
        summaries.append(summary)

        issue_payloads[issue_id] = {
            "issueId": issue_id,
            "projectDirName": dir_name,
            "updatedAt": mtime,
            "availability": availability,
            "project": data,
        }

        # Mark incremental upload vs skip using SHA-256 publish state
        for rel_posix in sorted(collected.keys()):
            item = collected[rel_posix]
            prev = bucket_state.get(item.r2_key)
            if (
                not force_r2
                and isinstance(prev, dict)
                and prev.get("sha256") == item.sha256
                and prev.get("size_bytes") == item.size_bytes
            ):
                item.action = "skip"
            else:
                item.action = "upload"
            all_r2.append(item)

        # Record every remaining file in this issue directory as excluded (local-only)
        real_root = issue_dir.resolve()
        for disk_file in sorted(p for p in real_root.rglob("*") if p.is_file()):
            rel_posix = disk_file.relative_to(real_root).as_posix()
            if rel_posix in collected:
                continue
            all_excluded.append(
                ExcludedFileItem(
                    issue_id=issue_id,
                    rel_path=rel_posix,
                    size_bytes=disk_file.stat().st_size,
                    reason=_exclude_reason(rel_posix),
                )
            )

    def compare_issues(a: dict[str, Any], b: dict[str, Any]) -> int:
        try:
            na = int(str(a.get("issueNumber") or ""))
            nb = int(str(b.get("issueNumber") or ""))
            if na != nb:
                return -1 if nb < na else 1
        except ValueError:
            pass
        da, db = str(a.get("date") or ""), str(b.get("date") or "")
        if da != db:
            return -1 if db < da else 1
        ia, ib = str(a.get("id") or ""), str(b.get("id") or "")
        return -1 if ia < ib else (1 if ia > ib else 0)

    summaries.sort(key=functools.cmp_to_key(compare_issues))

    catalog_payload = {
        "libraryName": resolved_root.name,
        "updatedAt": latest_mtime,
        "issues": summaries,
    }

    return PublishPlan(
        library_root=str(resolved_root),
        library_name=resolved_root.name,
        worker_name=worker_name,
        domain=domain,
        r2_bucket=r2_bucket,
        cdn_base=cdn_base.rstrip("/"),
        r2_prefix=r2_prefix.strip("/"),
        issues_count=len(summaries),
        r2_items=all_r2,
        excluded_items=all_excluded,
        catalog_payload=catalog_payload,
        issue_payloads=issue_payloads,
    )


def get_pinned_cf_bin() -> Path:
    cf_bin = STUDIO_DIR / "node_modules" / ".bin" / "cf"
    if not cf_bin.is_file():
        raise FileNotFoundError(
            f"Pinned cf CLI not found at {cf_bin}. Run `bun install` inside {STUDIO_DIR} first."
        )
    return cf_bin


def stage_worker_api_files(plan: PublishPlan) -> Path:
    api_dir = STUDIO_DIR / "public" / "api"
    if api_dir.exists():
        shutil.rmtree(api_dir)
    issues_dir = api_dir / "issues"
    issues_dir.mkdir(parents=True, exist_ok=True)

    (api_dir / "catalog.json").write_text(
        json.dumps(plan.catalog_payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    for issue_id, payload in plan.issue_payloads.items():
        (issues_dir / f"{issue_id}.json").write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
    return api_dir


def verify_build_output(plan: PublishPlan) -> dict[str, Any]:
    out_dir = STUDIO_DIR / ".cloudflare" / "output" / "v1" / "workers" / "default"
    cfg_path = out_dir / "worker.config.json"
    bundle_path = out_dir / "bundle" / "index.js"
    assets_dir = out_dir / "assets"

    if not cfg_path.is_file():
        raise RuntimeError(f"Build Output v1 missing worker.config.json: {cfg_path}")
    if not bundle_path.is_file() or bundle_path.stat().st_size == 0:
        raise RuntimeError(f"Build Output v1 missing Worker bundle: {bundle_path}")
    if not (assets_dir / "index.html").is_file():
        raise RuntimeError(f"Build Output v1 missing SPA index.html under {assets_dir}")
    if not (assets_dir / "api" / "catalog.json").is_file():
        raise RuntimeError(f"Build Output v1 missing compiled api/catalog.json under {assets_dir}")

    for issue_id in plan.issue_payloads:
        issue_json = assets_dir / "api" / "issues" / f"{issue_id}.json"
        if not issue_json.is_file():
            raise RuntimeError(f"Build Output v1 missing compiled issue JSON: {issue_json}")

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    if cfg.get("name") != plan.worker_name:
        raise RuntimeError(f"Worker name mismatch: expected {plan.worker_name!r}, got {cfg.get('name')!r}")
    if plan.domain:
        domains = cfg.get("domains") or []
        if plan.domain not in domains:
            raise RuntimeError(f"Expected custom domain {plan.domain!r} in worker.config.json, got {domains!r}")

    static_files = sorted(p for p in assets_dir.rglob("*") if p.is_file())
    static_total_bytes = sum(p.stat().st_size for p in static_files)
    return {
        "worker_config": cfg,
        "bundle_bytes": bundle_path.stat().st_size,
        "static_file_count": len(static_files),
        "static_total_bytes": static_total_bytes,
    }


def upload_r2_items(
    plan: PublishPlan,
    cf_bin: Path,
    *,
    dry_run: bool,
    concurrency: int = 4,
) -> dict[str, int]:
    to_upload = [item for item in plan.r2_items if item.action == "upload"]
    skipped = len(plan.r2_items) - len(to_upload)

    if dry_run or not to_upload:
        return {"uploaded": 0, "would_upload": len(to_upload), "skipped": skipped}

    library_root = Path(plan.library_root)
    state = load_publish_state(library_root)
    state.setdefault("buckets", {}).setdefault(plan.r2_bucket, {})
    lock = threading.Lock()
    total = len(to_upload)
    done = 0

    def push_one(item: R2MediaItem) -> None:
        nonlocal done
        cmd = [
            str(cf_bin),
            "r2",
            "objects",
            "put",
            item.r2_key,
            "--bucket-name",
            plan.r2_bucket,
            "--content-type",
            item.content_type,
            "--file",
            item.abs_path,
        ]
        proc = subprocess.run(cmd, cwd=str(STUDIO_DIR), capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(
                f"R2 upload failed for {item.r2_key} (exit {proc.returncode}): "
                f"{proc.stderr.strip() or proc.stdout.strip()}"
            )
        with lock:
            done += 1
            state["buckets"][plan.r2_bucket][item.r2_key] = {
                "sha256": item.sha256,
                "size_bytes": item.size_bytes,
                "content_type": item.content_type,
                "uploaded_at": int(time.time()),
            }
            save_publish_state(library_root, state)
            print(
                f"  [R2 {done}/{total}] {item.r2_key} ({format_bytes(item.size_bytes)}, {item.content_type})",
                flush=True,
            )

    workers = max(1, min(concurrency, total))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(push_one, item) for item in to_upload]
        for fut in concurrent.futures.as_completed(futures):
            fut.result()

    return {"uploaded": total, "would_upload": total, "skipped": skipped}


def build_and_deploy_worker(
    plan: PublishPlan,
    cf_bin: Path,
    *,
    dry_run: bool,
    keep_staged: bool,
) -> dict[str, Any]:
    api_dir = stage_worker_api_files(plan)
    env = os.environ.copy()
    env["MOVIE_WORKER_NAME"] = plan.worker_name
    env["MOVIE_WORKER_DOMAIN"] = plan.domain
    env["MOVIE_CDN_BASE"] = plan.cdn_base

    try:
        build_cmd = [str(cf_bin), "build", "--mode", "production"]
        build_proc = subprocess.run(build_cmd, cwd=str(STUDIO_DIR), env=env, capture_output=True, text=True, check=False)
        if build_proc.returncode != 0:
            raise RuntimeError(
                f"cf build failed (exit {build_proc.returncode}):\n{build_proc.stdout}\n{build_proc.stderr}"
            )

        output_info = verify_build_output(plan)

        deploy_cmd = [str(cf_bin), "deploy", "--prebuilt", "--mode", "production"]
        if dry_run:
            deploy_cmd.append("--dry-run")
        deploy_proc = subprocess.run(deploy_cmd, cwd=str(STUDIO_DIR), env=env, capture_output=True, text=True, check=False)
        if deploy_proc.returncode != 0:
            raise RuntimeError(
                f"cf deploy failed (exit {deploy_proc.returncode}):\n{deploy_proc.stdout}\n{deploy_proc.stderr}"
            )

        return {
            "build_output": output_info,
            "deploy_stdout": deploy_proc.stdout.strip(),
            "dry_run": dry_run,
        }
    finally:
        if not keep_staged and api_dir.exists():
            shutil.rmtree(api_dir)


def print_plan_report(plan: PublishPlan, *, dry_run: bool, skip_r2: bool, skip_worker: bool) -> None:
    upload_items = [i for i in plan.r2_items if i.action == "upload"]
    skip_items = [i for i in plan.r2_items if i.action == "skip"]
    r2_total_bytes = sum(i.size_bytes for i in plan.r2_items)
    upload_bytes = sum(i.size_bytes for i in upload_items)
    excluded_bytes = sum(i.size_bytes for i in plan.excluded_items)

    cat_summary: dict[str, tuple[int, int]] = {}
    for item in plan.r2_items:
        cnt, sz = cat_summary.get(item.category, (0, 0))
        cat_summary[item.category] = (cnt + 1, sz + item.size_bytes)

    mode_label = "DRY-RUN" if dry_run else "LIVE DEPLOY"
    print(f"=== Movie Maker Cloudflare Publish [{mode_label}] ===", flush=True)
    print(f"Library:   {plan.library_root} ({plan.issues_count} issue(s))", flush=True)
    print(f"Worker:    {plan.worker_name} -> https://{plan.domain or '<workers.dev>'} (No Access / No D1)", flush=True)
    print(f"R2 Bucket: {plan.r2_bucket} (prefix={plan.r2_prefix!r}) -> {plan.cdn_base}", flush=True)
    print("", flush=True)

    print("1) R2 Media Classification (heavy binary assets referenced by project.json):", flush=True)
    for cat in sorted(cat_summary):
        cnt, sz = cat_summary[cat]
        print(f"   - {cat:<10} {cnt:>3} file(s)  {format_bytes(sz):>10}", flush=True)
    print(
        f"   TOTAL R2: {len(plan.r2_items)} file(s), {format_bytes(r2_total_bytes)} "
        f"| to upload: {len(upload_items)} ({format_bytes(upload_bytes)}) "
        f"| unchanged cached: {len(skip_items)}"
        + (" [SKIPPED by --skip-r2]" if skip_r2 else ""),
        flush=True,
    )
    print("", flush=True)

    print("2) Worker Static Assets Classification (edge SPA + pre-compiled JSON, zero D1):", flush=True)
    print("   - /index.html + /assets/*.{js,css} + worker/index.ts (/api/health)", flush=True)
    print(f"   - /api/catalog.json ({plan.issues_count} issue summaries)", flush=True)
    for issue_id in sorted(plan.issue_payloads):
        print(f"   - /api/issues/{issue_id}.json (media URLs rewritten -> {plan.cdn_base})", flush=True)
    if skip_worker:
        print("   [SKIPPED by --skip-worker]", flush=True)
    print("", flush=True)

    print(
        f"3) Local-Only Excluded (NOT uploaded anywhere): "
        f"{len(plan.excluded_items)} file(s), {format_bytes(excluded_bytes)}",
        flush=True,
    )
    for ex in plan.excluded_items[:12]:
        print(f"   - {ex.issue_id}/{ex.rel_path} ({format_bytes(ex.size_bytes)}) -> {ex.reason}", flush=True)
    if len(plan.excluded_items) > 12:
        print(f"   ... and {len(plan.excluded_items) - 12} more local-only file(s)", flush=True)
    print("", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Classify and publish Movie Maker DI Screening Studio to Cloudflare R2 + Workers via cf CLI"
    )
    parser.add_argument("library", help="Film library root directory (or single issue folder)")
    parser.add_argument("--bucket", default=None, help="R2 bucket name (overrides .cf-publish.json)")
    parser.add_argument("--cdn-base", default=None, help="Public R2 CDN origin, e.g. https://cdn.example.com")
    parser.add_argument("--worker-name", default=None, help="Cloudflare Worker name (default: movie-maker)")
    parser.add_argument("--domain", default=None, help="Custom domain for Worker, e.g. studio.example.com")
    parser.add_argument("--prefix", default=None, help="R2 object key prefix (default: films)")
    parser.add_argument("--dry-run", action="store_true", help="Classify, build, and run cf deploy --dry-run (no remote writes)")
    parser.add_argument("--skip-r2", action="store_true", help="Skip R2 media upload (deploy Worker/JSON only)")
    parser.add_argument("--skip-worker", action="store_true", help="Upload R2 media only (skip Worker build & deploy)")
    parser.add_argument("--force-r2", action="store_true", help="Re-upload all R2 media, ignoring SHA-256 sync cache")
    parser.add_argument("--skip-validate", action="store_true", help="Skip validate_issue.py gate before publishing")
    parser.add_argument("--keep-staged", action="store_true", help="Keep studio/public/api/ after build for local inspection")
    parser.add_argument("--concurrency", type=int, default=4, help="Parallel R2 uploads via cf CLI (default: 4)")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON report")
    args = parser.parse_args()

    library_root = Path(args.library).expanduser().resolve()
    local_cfg = load_local_config(library_root)

    worker_name = (args.worker_name or os.environ.get("MOVIE_WORKER_NAME") or local_cfg.get("worker_name") or "movie-maker").strip()
    domain = (args.domain if args.domain is not None else os.environ.get("MOVIE_WORKER_DOMAIN", local_cfg.get("domain", ""))).strip()
    r2_bucket = (args.bucket or os.environ.get("MOVIE_R2_BUCKET") or local_cfg.get("r2_bucket") or "").strip()
    cdn_base = (args.cdn_base or os.environ.get("MOVIE_CDN_BASE") or local_cfg.get("cdn_base") or "").strip()
    r2_prefix = (args.prefix if args.prefix is not None else os.environ.get("MOVIE_R2_PREFIX", local_cfg.get("r2_prefix", "films"))).strip()

    if not cdn_base:
        raise SystemExit("ERROR: --cdn-base (or cdn_base in .cf-publish.json) is required, e.g. https://cdn.example.com")
    if not args.skip_r2 and not r2_bucket:
        raise SystemExit("ERROR: --bucket (or r2_bucket in .cf-publish.json) is required unless --skip-r2 is set")

    if not args.skip_validate:
        report = validate_target(library_root, skip_media=False, probe_media=True)
        if not report["ok"]:
            print("ERROR: Library failed validate_issue.py gate; fix errors before publishing:", file=sys.stderr)
            for err in report["errors"]:
                print(f"  [LIBRARY] {err}", file=sys.stderr)
            for item in report["issues"]:
                for err in item["errors"]:
                    print(f"  [{item.get('id') or item['issue_dir']}] {err}", file=sys.stderr)
            raise SystemExit(1)

    plan = classify_library(
        library_root,
        worker_name=worker_name,
        domain=domain,
        r2_bucket=r2_bucket,
        cdn_base=cdn_base,
        r2_prefix=r2_prefix,
        force_r2=args.force_r2,
    )

    if not args.as_json:
        print_plan_report(plan, dry_run=args.dry_run, skip_r2=args.skip_r2, skip_worker=args.skip_worker)

    cf_bin = get_pinned_cf_bin()
    r2_result: dict[str, Any] = {"skipped_stage": args.skip_r2}
    if not args.skip_r2:
        r2_result = upload_r2_items(plan, cf_bin, dry_run=args.dry_run, concurrency=args.concurrency)
        if not args.as_json:
            if args.dry_run:
                print(f"[R2 DRY-RUN] Would upload {r2_result['would_upload']} file(s), skip {r2_result['skipped']} cached.", flush=True)
            else:
                print(f"[R2 DONE] Uploaded {r2_result['uploaded']} file(s), skipped {r2_result['skipped']} cached.", flush=True)

    worker_result: dict[str, Any] = {"skipped_stage": args.skip_worker}
    if not args.skip_worker:
        worker_result = build_and_deploy_worker(
            plan,
            cf_bin,
            dry_run=args.dry_run,
            keep_staged=args.keep_staged,
        )
        if not args.as_json:
            out = worker_result["build_output"]
            tag = "WORKER DRY-RUN" if args.dry_run else "WORKER DEPLOYED"
            print(
                f"[{tag}] bundle={format_bytes(out['bundle_bytes'])}, "
                f"static_assets={out['static_file_count']} file(s) ({format_bytes(out['static_total_bytes'])})",
                flush=True,
            )
            if worker_result["deploy_stdout"]:
                print(worker_result["deploy_stdout"], flush=True)

    if args.as_json:
        print(
            json.dumps(
                {
                    "dry_run": args.dry_run,
                    "worker_name": plan.worker_name,
                    "domain": plan.domain,
                    "r2_bucket": plan.r2_bucket,
                    "cdn_base": plan.cdn_base,
                    "r2_prefix": plan.r2_prefix,
                    "issues_count": plan.issues_count,
                    "r2_items": [asdict(i) for i in plan.r2_items],
                    "excluded_items": [asdict(i) for i in plan.excluded_items],
                    "r2_result": r2_result,
                    "worker_result": worker_result,
                },
                ensure_ascii=False,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
