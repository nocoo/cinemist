#!/usr/bin/env python3.11
"""Smart Cloudflare R2 + D1 + Workers publisher for Movie Maker DI Screening Studio.

Automatically classifies every file in a multi-issue film library:
  1. Heavy media referenced by each issue's project.json -> Cloudflare R2 (CDN)
  2. Issue catalog & detail records (with CDN URLs)      -> Cloudflare D1 (SQLite)
  3. Lightweight Vite SPA + D1-backed /api/* routes      -> Cloudflare Worker
  4. Local-only intermediates (production/, audio/, lossless poster master,
     unreferenced takes, raw project.json)               -> Excluded

Uses the studio's pinned `cf` CLI (`studio/node_modules/.bin/cf`) for R2 uploads,
D1 migrations & parameterized upserts, Build Output v1 compilation, and prebuilt
Worker deployment.

Usage:
  python3.11 scripts/publish_cf.py /path/to/films --dry-run
  python3.11 scripts/publish_cf.py /path/to/films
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
import struct
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote

from validate_issue import check_isolated_path, discover_issue_dirs, validate_issue

STUDIO_DIR = Path(__file__).resolve().parents[1] / "studio"
MIGRATIONS_DIR = STUDIO_DIR / "migrations"
CONFIG_FILENAME = ".cf-publish.json"
STATE_FILENAME = ".publish-state.json"
THUMB_CACHE_DIRNAME = ".thumb-cache"
MAX_R2_SINGLE_PUT_BYTES = 300 * 1024 * 1024  # cf r2 objects put ceiling (300 MB)
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

# Responsive Retina (2x/3x DPR) WebP derivative specs per UI slot:
# - thumb (480w, q86): 56x32 rail items, 44x25 ref compare buttons, 120x68 script table (4x-8x Retina)
# - poster (1200w, q90): 3:4 theatrical posters in lobby showcase (440px @ 2.7x) & mobile (390px @ 3x)
# - preview (2560w, q90): full-screen 16:9 console monitors, wall cards & 4x4 QA sheets (native up to 2.5K/5K Retina)
THUMB_WIDTH = 480
POSTER_PREVIEW_WIDTH = 1200
PREVIEW_WIDTH = 2560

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

LOCAL_ONLY_FILENAMES = {".DS_Store", "Thumbs.db", ".cf-publish.json", ".publish-state.json"}

UPSERT_ISSUE_SQL = """
INSERT INTO issues (
  id, dir_name, issue_number, sort_num, date, status,
  title, english_title, logline, poster_url, library_name,
  summary_json, detail_json, content_sha256, updated_at, published_at
) VALUES (
  ?, ?, ?, CAST(NULLIF(?, '') AS INTEGER), ?, ?,
  ?, ?, ?, ?, ?,
  ?, ?, ?, CAST(? AS INTEGER), CAST(? AS INTEGER)
)
ON CONFLICT(id) DO UPDATE SET
  dir_name = excluded.dir_name,
  issue_number = excluded.issue_number,
  sort_num = excluded.sort_num,
  date = excluded.date,
  status = excluded.status,
  title = excluded.title,
  english_title = excluded.english_title,
  logline = excluded.logline,
  poster_url = excluded.poster_url,
  library_name = excluded.library_name,
  summary_json = excluded.summary_json,
  detail_json = excluded.detail_json,
  content_sha256 = excluded.content_sha256,
  updated_at = excluded.updated_at,
  published_at = excluded.published_at
""".strip()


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
class D1IssueRecord:
    issue_id: str
    dir_name: str
    issue_number: str
    sort_num: int | None
    date: str
    status: str
    title: str
    english_title: str
    logline: str
    poster_url: str
    library_name: str
    summary_json: str
    detail_json: str
    content_sha256: str
    updated_at: int
    action: str = "upsert"  # "upsert" | "skip"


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
    d1_name: str
    d1_id: str
    issues_count: int
    r2_items: list[R2MediaItem]
    d1_records: list[D1IssueRecord]
    excluded_items: list[ExcludedFileItem]
    skipped_issues: list[dict[str, str]] = field(default_factory=list)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_image_width(path: Path) -> int | None:
    try:
        with path.open("rb") as fh:
            head = fh.read(32)
            if len(head) >= 24 and head[:8] == b"\x89PNG\r\n\x1a\n":
                return struct.unpack(">I", head[16:20])[0]
            if len(head) >= 2 and head[:2] == b"\xff\xd8":
                fh.seek(2)
                while True:
                    marker_prefix = fh.read(1)
                    if not marker_prefix:
                        return None
                    if marker_prefix != b"\xff":
                        continue
                    marker = fh.read(1)
                    while marker == b"\xff":
                        marker = fh.read(1)
                    if not marker:
                        return None
                    code = marker[0]
                    if code in (0xD8, 0xD9, 0x01) or (0xD0 <= code <= 0xD7):
                        continue
                    seg_len_raw = fh.read(2)
                    if len(seg_len_raw) < 2:
                        return None
                    seg_len = struct.unpack(">H", seg_len_raw)[0]
                    if code in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                        sof = fh.read(5)
                        if len(sof) < 5:
                            return None
                        return struct.unpack(">H", sof[3:5])[0]
                    fh.seek(max(0, seg_len - 2), os.SEEK_CUR)
    except OSError:
        return None
    return None


def ensure_image_derivative(
    src_path: Path,
    src_sha256: str,
    cache_root: Path,
    issue_id: str,
    target_width: int,
    quality: int,
) -> Path | None:
    if src_path.suffix.lower() not in IMAGE_EXTS:
        return None

    cwebp_bin = shutil.which("cwebp")
    magick_bin = shutil.which("magick")
    ffmpeg_bin = shutil.which("ffmpeg")
    if not (cwebp_bin or magick_bin or ffmpeg_bin):
        return None

    ext = ".webp" if (cwebp_bin or magick_bin) else ".jpg"
    out_dir = cache_root / issue_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{src_sha256[:12]}-w{target_width}-q{quality}{ext}"
    if out_path.is_file() and out_path.stat().st_size > 0:
        return out_path

    actual_w = read_image_width(src_path)
    needs_resize = actual_w is not None and actual_w > target_width
    tmp_path = out_path.with_name(f".{out_path.name}.tmp{ext}")

    if cwebp_bin:
        cmd = [
            cwebp_bin,
            "-quiet",
            "-mt",
            "-sharp_yuv",
            "-q",
            str(quality),
        ]
        if needs_resize:
            cmd.extend(["-resize", str(target_width), "0"])
        cmd.extend([str(src_path), "-o", str(tmp_path)])
    elif magick_bin:
        cmd = [
            magick_bin,
            str(src_path),
            "-auto-orient",
            "-strip",
        ]
        if needs_resize:
            cmd.extend(["-resize", f"{target_width}x>"])
        cmd.extend(["-quality", str(quality), str(tmp_path)])
    else:
        cmd = [
            str(ffmpeg_bin),
            "-v",
            "error",
            "-y",
            "-i",
            str(src_path),
            "-vf",
            f"scale='min({target_width},iw)':-2",
            "-q:v",
            "2",
            str(tmp_path),
        ]

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not tmp_path.is_file() or tmp_path.stat().st_size == 0:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        return None
    # When keeping native resolution, skip derivative only if it grew larger than the source file
    if not needs_resize and tmp_path.stat().st_size >= src_path.stat().st_size:
        tmp_path.unlink(missing_ok=True)
        return None
    tmp_path.replace(out_path)
    return out_path


def _register_thumb_variant(
    src_item: R2MediaItem,
    cache_root: Path,
    cdn_base: str,
    r2_prefix: str,
    target_width: int,
    quality: int,
    thumbs_collected: dict[str, R2MediaItem],
) -> str:
    src_path = Path(src_item.abs_path)
    out_path = ensure_image_derivative(
        src_path,
        src_item.sha256,
        cache_root,
        src_item.issue_id,
        target_width,
        quality,
    )
    if out_path is None:
        return src_item.cdn_url

    rel_stem = Path(src_item.rel_path).with_suffix("").as_posix().replace("/", "__")
    thumb_rel = f"_thumbs/{rel_stem}__w{target_width}{out_path.suffix}"
    if thumb_rel in thumbs_collected:
        return thumbs_collected[thumb_rel].cdn_url

    digest = sha256_file(out_path)
    size_bytes = out_path.stat().st_size
    prefix_clean = r2_prefix.strip("/")
    r2_key = (
        f"{prefix_clean}/{src_item.issue_id}/{thumb_rel}"
        if prefix_clean
        else f"{src_item.issue_id}/{thumb_rel}"
    )
    encoded_key = encode_rel_posix(r2_key)
    cdn_url = f"{cdn_base.rstrip('/')}/{encoded_key}?v={digest[:8]}"

    thumbs_collected[thumb_rel] = R2MediaItem(
        issue_id=src_item.issue_id,
        rel_path=thumb_rel,
        abs_path=str(out_path),
        r2_key=r2_key,
        cdn_url=cdn_url,
        content_type=guess_mime(out_path),
        size_bytes=size_bytes,
        sha256=digest,
        category="thumbs",
    )
    return cdn_url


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
        return {"version": 1, "buckets": {}, "d1": {}}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("version", 1)
            if not isinstance(data.get("buckets"), dict):
                data["buckets"] = {}
            if not isinstance(data.get("d1"), dict):
                data["d1"] = {}
            return data
    except json.JSONDecodeError:
        pass
    return {"version": 1, "buckets": {}, "d1": {}}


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
        return "compiled & synced into D1 issues table"
    if name in LOCAL_ONLY_FILENAMES or name.endswith(".pyc") or "__pycache__" in rel_posix.split("/"):
        return "OS or cache artifact"
    if top == "production":
        return "local-only production scripts & configs"
    if top == "audio":
        return "local-only raw unmixed audio source"
    if name == "poster_3x4_master.png":
        return "local-only lossless C2PA poster master (site uses cover_3x4.jpg)"
    return "unreferenced local archive / take"


def _parse_sort_num(issue_number: str) -> int | None:
    try:
        return int(issue_number.strip())
    except ValueError:
        return None


def select_issue_dirs(
    library_root: Path,
    *,
    only_mastered: bool = False,
) -> tuple[list[Path], list[dict[str, str]]]:
    issue_dirs = discover_issue_dirs(library_root)
    if not only_mastered:
        return issue_dirs, []

    selected: list[Path] = []
    skipped: list[dict[str, str]] = []
    for issue_dir in issue_dirs:
        manifest_path = issue_dir / "project.json"
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            selected.append(issue_dir)
            continue
        issue_meta = raw.get("issue") if isinstance(raw.get("issue"), dict) else {}
        status = str(issue_meta.get("status") or "").strip()
        if status == "mastered":
            selected.append(issue_dir)
        else:
            skipped.append(
                {
                    "id": str(raw.get("id") or issue_dir.name),
                    "dir_name": issue_dir.name,
                    "title": str(raw.get("title") or issue_dir.name),
                    "status": status or "unknown",
                }
            )
    return selected, skipped


def classify_library(
    library_root: Path,
    *,
    worker_name: str,
    domain: str,
    r2_bucket: str,
    cdn_base: str,
    r2_prefix: str = "films",
    d1_name: str = "cinemist",
    d1_id: str = "",
    force_r2: bool = False,
    force_d1: bool = False,
    generate_thumbs: bool = True,
    only_mastered: bool = False,
) -> PublishPlan:
    resolved_root = library_root.expanduser().resolve()
    issue_dirs, skipped_issues = select_issue_dirs(resolved_root, only_mastered=only_mastered)
    if not issue_dirs:
        if only_mastered and skipped_issues:
            raise FileNotFoundError(
                f"No mastered issues (issue.status == 'mastered') found in {resolved_root}; "
                f"skipped {len(skipped_issues)} WIP issue(s)."
            )
        raise FileNotFoundError(f"No project.json found in {resolved_root} or its immediate subdirectories")

    state = load_publish_state(resolved_root)
    bucket_state: dict[str, dict[str, Any]] = state.get("buckets", {}).get(r2_bucket, {})
    d1_state_key = d1_id or d1_name
    d1_state: dict[str, dict[str, Any]] = state.get("d1", {}).get(d1_state_key, {})
    thumb_cache_root = resolved_root / THUMB_CACHE_DIRNAME

    all_r2: list[R2MediaItem] = []
    all_d1: list[D1IssueRecord] = []
    all_excluded: list[ExcludedFileItem] = []
    library_name = resolved_root.name

    for issue_dir in issue_dirs:
        manifest_path = issue_dir / "project.json"
        mtime = int(manifest_path.stat().st_mtime * 1000)

        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        dir_name = issue_dir.name
        issue_id = (raw.get("id") or dir_name).strip() if isinstance(raw.get("id"), str) else dir_name
        data = copy.deepcopy(raw)
        data["id"] = issue_id

        collected: dict[str, R2MediaItem] = {}
        thumbs_collected: dict[str, R2MediaItem] = {}

        def resolve(path_val: Any) -> tuple[str, bool]:
            return _resolve_issue_media(issue_dir, issue_id, path_val, cdn_base, r2_prefix, collected)

        def make_variant(path_val: Any, width: int, quality: int, fallback_url: str) -> str:
            if not generate_thumbs or not fallback_url or not isinstance(path_val, str):
                return fallback_url
            errs: list[str] = []
            resolved_p = check_isolated_path(path_val, issue_dir, "thumb", errs)
            if errs or resolved_p is None:
                return fallback_url
            rel_posix = resolved_p.relative_to(issue_dir.resolve()).as_posix()
            src_item = collected.get(rel_posix)
            if src_item is None:
                return fallback_url
            return _register_thumb_variant(
                src_item,
                thumb_cache_root,
                cdn_base,
                r2_prefix,
                width,
                quality,
                thumbs_collected,
            )

        assets = data.get("assets") if isinstance(data.get("assets"), list) else []
        asset_url_map: dict[str, dict[str, str]] = {}
        assets_ready = 0
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            url, exists = resolve(asset.get("file"))
            preview_url = make_variant(asset.get("file"), PREVIEW_WIDTH, 90, url) if exists else ""
            thumb_url = make_variant(asset.get("file"), THUMB_WIDTH, 86, url) if exists else ""
            asset["src"] = url
            asset["preview_src"] = preview_url
            asset["thumb_src"] = thumb_url
            asset["file_exists"] = exists
            if exists:
                assets_ready += 1
            if isinstance(asset.get("id"), str) and url:
                asset_url_map[asset["id"]] = {
                    "src": url,
                    "preview_src": preview_url,
                    "thumb_src": thumb_url,
                }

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
            av_entry = asset_url_map.get(av_id) if av_id else None
            member["avatar_src"] = av_entry["src"] if av_entry else ""
            member["avatar_preview_src"] = av_entry["preview_src"] if av_entry else ""
            member["avatar_thumb_src"] = av_entry["thumb_src"] if av_entry else ""

        shots = data.get("shots") if isinstance(data.get("shots"), list) else []
        clips_ready = 0
        keyframes_ready = 0
        for shot in shots:
            if not isinstance(shot, dict):
                continue
            clip_url, clip_ok = resolve(shot.get("clip"))
            hd_url, hd_ok = resolve(shot.get("hd_clip"))
            kf_url, kf_ok = resolve(shot.get("keyframe"))
            kf_preview = make_variant(shot.get("keyframe"), PREVIEW_WIDTH, 90, kf_url) if kf_ok else ""
            kf_thumb = make_variant(shot.get("keyframe"), THUMB_WIDTH, 86, kf_url) if kf_ok else ""
            shot["clip_src"] = clip_url
            shot["hd_src"] = hd_url
            shot["keyframe_src"] = kf_url
            shot["keyframe_preview_src"] = kf_preview
            shot["keyframe_thumb_src"] = kf_thumb
            if clip_ok or hd_ok:
                clips_ready += 1
            if kf_ok:
                keyframes_ready += 1
            refs = shot.get("refs") if isinstance(shot.get("refs"), list) else []
            shot["ref_previews"] = [
                {
                    "id": ref_id,
                    "src": asset_url_map[ref_id]["src"],
                    "thumb_src": asset_url_map[ref_id]["thumb_src"],
                }
                for ref_id in refs
                if isinstance(ref_id, str) and ref_id in asset_url_map
            ]

        cut = data.get("cut") if isinstance(data.get("cut"), dict) else {}
        cut_video_url, cut_video_ok = resolve(cut.get("video"))
        cut_cover_raw = cut.get("cover") or raw.get("poster")
        cut_cover_url, cut_cover_ok = resolve(cut_cover_raw)
        cut_qa_url, cut_qa_ok = resolve(cut.get("qa_sheet"))
        cut["video_src"] = cut_video_url
        cut["cover_src"] = cut_cover_url
        cut["cover_preview_src"] = (
            make_variant(cut_cover_raw, POSTER_PREVIEW_WIDTH, 90, cut_cover_url) if cut_cover_ok else ""
        )
        cut["qa_sheet_src"] = cut_qa_url
        cut["qa_sheet_preview_src"] = (
            make_variant(cut.get("qa_sheet"), PREVIEW_WIDTH, 90, cut_qa_url) if cut_qa_ok else ""
        )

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
        del_cover_raw = delivery.get("cover") or raw.get("poster") or cut.get("cover")
        del_cover_url, del_cover_ok = resolve(del_cover_raw)
        del_qa_raw = delivery.get("qa_sheet") or cut.get("qa_sheet")
        del_qa_url, del_qa_ok = resolve(del_qa_raw)
        delivery["video_src"] = del_video_url
        delivery["cover_src"] = del_cover_url
        delivery["cover_preview_src"] = (
            make_variant(del_cover_raw, POSTER_PREVIEW_WIDTH, 90, del_cover_url) if del_cover_ok else ""
        )
        delivery["qa_sheet_src"] = del_qa_url
        delivery["qa_sheet_preview_src"] = (
            make_variant(del_qa_raw, PREVIEW_WIDTH, 90, del_qa_url) if del_qa_ok else ""
        )
        data["delivery"] = delivery

        poster_raw = raw.get("poster") or delivery.get("cover") or cut.get("cover")
        poster_url, poster_ok = resolve(poster_raw)
        poster_thumb_url = (
            make_variant(poster_raw, POSTER_PREVIEW_WIDTH, 90, poster_url) if poster_ok else ""
        )
        data["poster_src"] = poster_url
        data["poster_thumb_src"] = poster_thumb_url

        availability = {
            "script": len(shots) > 0 or bool(data.get("logline") or data.get("intent")),
            "lookdev": len(assets) > 0 or assets_ready > 0,
            "casting": len(cast) > 0 or voices_ready > 0,
            "dailies": clips_ready > 0 or any(bool(s.get("clip") or s.get("hd_clip")) for s in shots if isinstance(s, dict)),
            "mixing": cut_video_ok or stems_ready > 0 or cut_qa_ok,
            "mastering": del_video_ok or del_cover_ok or bool(delivery.get("ledger")) or cut_video_ok,
        }

        issue_meta = raw.get("issue") if isinstance(raw.get("issue"), dict) else {}
        specs = delivery.get("specs") if isinstance(delivery.get("specs"), dict) else (
            cut.get("specs") if isinstance(cut.get("specs"), dict) else {}
        )
        ledger = delivery.get("ledger") if isinstance(delivery.get("ledger"), dict) else {}

        issue_number = str(issue_meta.get("number") or "01")
        date_str = str(issue_meta.get("date") or "")
        status_str = str(issue_meta.get("status") or ("mastered" if del_video_ok else "preprod"))
        title_str = str(raw.get("title") or dir_name)
        english_title = str(raw.get("english_title") or "")
        logline_str = str(raw.get("logline") or raw.get("intent") or "")

        summary = {
            "id": issue_id,
            "dirName": dir_name,
            "issueNumber": issue_number,
            "date": date_str,
            "status": status_str,
            "tags": issue_meta.get("tags") if isinstance(issue_meta.get("tags"), list) else [],
            "title": title_str,
            "englishTitle": english_title,
            "logline": logline_str,
            "durationTarget": raw.get("duration_target") or "—",
            "aspect": raw.get("aspect") or "16:9",
            "fps": raw.get("fps") if isinstance(raw.get("fps"), (int, float)) else 24,
            "dialogueMode": raw.get("dialogue_mode") or "",
            "posterUrl": poster_url,
            "posterThumbUrl": poster_thumb_url,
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

        detail = {
            "issueId": issue_id,
            "projectDirName": dir_name,
            "updatedAt": mtime,
            "availability": availability,
            "project": data,
        }

        summary_json = json.dumps(summary, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        detail_json = json.dumps(detail, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        content_sha = sha256_text(f"{library_name}\n{summary_json}\n{detail_json}")

        prev_d1 = d1_state.get(issue_id)
        d1_action = (
            "skip"
            if (not force_d1 and isinstance(prev_d1, dict) and prev_d1.get("content_sha256") == content_sha)
            else "upsert"
        )

        all_d1.append(
            D1IssueRecord(
                issue_id=issue_id,
                dir_name=dir_name,
                issue_number=issue_number,
                sort_num=_parse_sort_num(issue_number),
                date=date_str,
                status=status_str,
                title=title_str,
                english_title=english_title,
                logline=logline_str,
                poster_url=poster_url,
                library_name=library_name,
                summary_json=summary_json,
                detail_json=detail_json,
                content_sha256=content_sha,
                updated_at=mtime,
                action=d1_action,
            )
        )

        # Mark incremental R2 upload vs skip using SHA-256 publish state (originals + generated WebP thumbs)
        combined_r2 = {**collected, **thumbs_collected}
        for rel_posix in sorted(combined_r2.keys()):
            item = combined_r2[rel_posix]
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

    def compare_records(a: D1IssueRecord, b: D1IssueRecord) -> int:
        if a.sort_num is not None and b.sort_num is not None and a.sort_num != b.sort_num:
            return -1 if b.sort_num < a.sort_num else 1
        if (a.sort_num is None) != (b.sort_num is None):
            return 1 if a.sort_num is None else -1
        if a.date != b.date:
            return -1 if b.date < a.date else 1
        return -1 if a.issue_id < b.issue_id else (1 if a.issue_id > b.issue_id else 0)

    all_d1.sort(key=functools.cmp_to_key(compare_records))

    return PublishPlan(
        library_root=str(resolved_root),
        library_name=library_name,
        worker_name=worker_name,
        domain=domain,
        r2_bucket=r2_bucket,
        cdn_base=cdn_base.rstrip("/"),
        r2_prefix=r2_prefix.strip("/"),
        d1_name=d1_name,
        d1_id=d1_id,
        issues_count=len(all_d1),
        r2_items=all_r2,
        d1_records=all_d1,
        excluded_items=all_excluded,
        skipped_issues=skipped_issues,
    )


def get_pinned_cf_bin() -> Path:
    cf_bin = STUDIO_DIR / "node_modules" / ".bin" / "cf"
    if not cf_bin.is_file():
        raise FileNotFoundError(
            f"Pinned cf CLI not found at {cf_bin}. Run `bun install` inside {STUDIO_DIR} first."
        )
    return cf_bin


def _run_cf_with_retry(
    cmd: list[str],
    *,
    env: dict[str, str] | None = None,
    attempts: int = 3,
    label: str = "cf command",
) -> subprocess.CompletedProcess[str]:
    run_env = (env or os.environ).copy()
    run_env.setdefault("CI", "1")
    last_proc: subprocess.CompletedProcess[str] | None = None
    for attempt in range(1, attempts + 1):
        proc = subprocess.run(
            cmd,
            cwd=str(STUDIO_DIR),
            env=run_env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            return proc
        last_proc = proc
        if attempt < attempts:
            time.sleep(1.5 * attempt)
    detail = (last_proc.stderr.strip() or last_proc.stdout.strip()) if last_proc else "unknown error"
    code = last_proc.returncode if last_proc else 1
    raise RuntimeError(f"{label} failed after {attempts} attempt(s) (exit {code}): {detail}")


def _cf_env(plan: PublishPlan) -> dict[str, str]:
    env = os.environ.copy()
    env["MOVIE_WORKER_NAME"] = plan.worker_name
    env["MOVIE_WORKER_DOMAIN"] = plan.domain
    env["MOVIE_CDN_BASE"] = plan.cdn_base
    env["MOVIE_D1_NAME"] = plan.d1_name
    env["MOVIE_D1_ID"] = plan.d1_id
    return env


def upload_r2_items(
    plan: PublishPlan,
    cf_bin: Path,
    *,
    dry_run: bool,
    concurrency: int = 2,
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
        _run_cf_with_retry(cmd, attempts=3, label=f"R2 upload {item.r2_key}")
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


def build_upsert_body(rec: D1IssueRecord, published_at: int) -> dict[str, Any]:
    return {
        "sql": UPSERT_ISSUE_SQL,
        "params": [
            rec.issue_id,
            rec.dir_name,
            rec.issue_number,
            "" if rec.sort_num is None else str(rec.sort_num),
            rec.date,
            rec.status,
            rec.title,
            rec.english_title,
            rec.logline,
            rec.poster_url,
            rec.library_name,
            rec.summary_json,
            rec.detail_json,
            rec.content_sha256,
            str(rec.updated_at),
            str(published_at),
        ],
    }


def sync_d1_records(
    plan: PublishPlan,
    cf_bin: Path,
    *,
    dry_run: bool,
    prune_d1: bool = False,
    local_persist: Path | None = None,
) -> dict[str, Any]:
    if not MIGRATIONS_DIR.is_dir():
        raise FileNotFoundError(f"D1 migrations directory not found: {MIGRATIONS_DIR}")

    to_upsert = [rec for rec in plan.d1_records if rec.action == "upsert"]
    skipped = len(plan.d1_records) - len(to_upsert)

    env = _cf_env(plan)
    local_flags = ["--local", "--persist-to", str(local_persist)] if local_persist else []
    db_target = plan.d1_id

    if dry_run:
        list_cmd = [
            str(cf_bin),
            "d1",
            "migrations",
            "list",
            db_target,
            "--dir",
            str(MIGRATIONS_DIR),
            *local_flags,
        ]
        proc = _run_cf_with_retry(list_cmd, env=env, attempts=2, label="D1 migrations list")
        return {
            "migrations_preview": proc.stdout.strip(),
            "upserted": 0,
            "would_upsert": len(to_upsert),
            "skipped": skipped,
            "pruned": 0,
        }

    apply_cmd = [
        str(cf_bin),
        "d1",
        "migrations",
        "apply",
        db_target,
        "--dir",
        str(MIGRATIONS_DIR),
        *local_flags,
    ]
    apply_proc = _run_cf_with_retry(apply_cmd, env=env, attempts=3, label="D1 migrations apply")

    library_root = Path(plan.library_root)
    state = load_publish_state(library_root)
    d1_state_key = plan.d1_id or plan.d1_name
    state.setdefault("d1", {}).setdefault(d1_state_key, {})

    now_ms = int(time.time() * 1000)
    total = len(to_upsert)
    for idx, rec in enumerate(to_upsert, 1):
        body = build_upsert_body(rec, now_ms)
        query_cmd = [
            str(cf_bin),
            "d1",
            "query",
            db_target,
            "--body",
            json.dumps(body, ensure_ascii=False, separators=(",", ":")),
            *local_flags,
        ]
        _run_cf_with_retry(query_cmd, env=env, attempts=3, label=f"D1 upsert {rec.issue_id}")
        if not local_persist:
            state["d1"][d1_state_key][rec.issue_id] = {
                "content_sha256": rec.content_sha256,
                "updated_at": rec.updated_at,
                "published_at": now_ms,
            }
            save_publish_state(library_root, state)
        print(
            f"  [D1 {idx}/{total}] upsert {rec.issue_id} (#{rec.issue_number} {rec.title}, "
            f"{format_bytes(len(rec.detail_json.encode('utf-8')))})",
            flush=True,
        )

    pruned = 0
    if prune_d1 and plan.d1_records:
        keep_ids = [rec.issue_id for rec in plan.d1_records]
        placeholders = ", ".join("?" for _ in keep_ids)
        prune_body = {
            "sql": f"DELETE FROM issues WHERE id NOT IN ({placeholders})",
            "params": keep_ids,
        }
        prune_cmd = [
            str(cf_bin),
            "d1",
            "query",
            db_target,
            "--body",
            json.dumps(prune_body, ensure_ascii=False, separators=(",", ":")),
            *local_flags,
        ]
        _run_cf_with_retry(prune_cmd, env=env, attempts=2, label="D1 prune")
        pruned = 1

    return {
        "migrations_applied": apply_proc.stdout.strip(),
        "upserted": total,
        "would_upsert": total,
        "skipped": skipped,
        "pruned": pruned,
    }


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

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    if cfg.get("name") != plan.worker_name:
        raise RuntimeError(f"Worker name mismatch: expected {plan.worker_name!r}, got {cfg.get('name')!r}")
    if plan.domain:
        domains = cfg.get("domains") or []
        if plan.domain not in domains:
            raise RuntimeError(f"Expected custom domain {plan.domain!r} in worker.config.json, got {domains!r}")

    db_binding = (cfg.get("env") or {}).get("DB") or {}
    if db_binding.get("type") != "d1":
        raise RuntimeError(f"Expected D1 binding env.DB in worker.config.json, got {db_binding!r}")
    if plan.d1_id and db_binding.get("id") != plan.d1_id:
        raise RuntimeError(f"D1 binding id mismatch: expected {plan.d1_id!r}, got {db_binding.get('id')!r}")

    static_files = sorted(p for p in assets_dir.rglob("*") if p.is_file())
    static_total_bytes = sum(p.stat().st_size for p in static_files)
    return {
        "worker_config": cfg,
        "bundle_bytes": bundle_path.stat().st_size,
        "static_file_count": len(static_files),
        "static_total_bytes": static_total_bytes,
    }


def build_and_deploy_worker(
    plan: PublishPlan,
    cf_bin: Path,
    *,
    dry_run: bool,
) -> dict[str, Any]:
    env = _cf_env(plan)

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


def print_plan_report(
    plan: PublishPlan,
    *,
    dry_run: bool,
    skip_r2: bool,
    skip_d1: bool,
    skip_worker: bool,
) -> None:
    upload_items = [i for i in plan.r2_items if i.action == "upload"]
    skip_items = [i for i in plan.r2_items if i.action == "skip"]
    r2_total_bytes = sum(i.size_bytes for i in plan.r2_items)
    upload_bytes = sum(i.size_bytes for i in upload_items)
    excluded_bytes = sum(i.size_bytes for i in plan.excluded_items)

    d1_upserts = [r for r in plan.d1_records if r.action == "upsert"]
    d1_skips = len(plan.d1_records) - len(d1_upserts)

    cat_summary: dict[str, tuple[int, int]] = {}
    for item in plan.r2_items:
        cnt, sz = cat_summary.get(item.category, (0, 0))
        cat_summary[item.category] = (cnt + 1, sz + item.size_bytes)

    mode_label = "DRY-RUN" if dry_run else "LIVE DEPLOY"
    print(f"=== Cinemist Cloudflare Publish [{mode_label}] ===", flush=True)
    print(f"Library:   {plan.library_root} ({plan.issues_count} issue(s))", flush=True)
    if plan.skipped_issues:
        skipped_desc = ", ".join(f"{s['id']} ({s['status']})" for s in plan.skipped_issues)
        print(f"Skipped:   {len(plan.skipped_issues)} WIP issue(s) excluded by only_mastered: {skipped_desc}", flush=True)
    print(f"Worker:    {plan.worker_name} -> https://{plan.domain or '<workers.dev>'} (Public / No Access)", flush=True)
    print(f"D1 DB:     {plan.d1_name} ({plan.d1_id or 'local'})", flush=True)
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

    print("2) D1 Metadata Classification (SQL migrations + issue catalog/detail rows):", flush=True)
    for rec in plan.d1_records:
        sz = len(rec.summary_json.encode("utf-8")) + len(rec.detail_json.encode("utf-8"))
        print(
            f"   - [{rec.action.upper():<6}] {rec.issue_id} (#{rec.issue_number} {rec.title}, "
            f"status={rec.status}, payload={format_bytes(sz)})",
            flush=True,
        )
    print(
        f"   TOTAL D1: {len(plan.d1_records)} issue(s) | to upsert: {len(d1_upserts)} | unchanged cached: {d1_skips}"
        + (" [SKIPPED by --skip-d1]" if skip_d1 else ""),
        flush=True,
    )
    print("", flush=True)

    print("3) Worker Bundle Classification (edge SPA + D1-backed /api/* routes):", flush=True)
    print("   - /index.html + /assets/*.{js,css} (Workers Static Assets)", flush=True)
    print("   - worker/index.ts -> /api/health, /api/catalog.json, /api/issues/:id.json (D1 binding DB)", flush=True)
    if skip_worker:
        print("   [SKIPPED by --skip-worker]", flush=True)
    print("", flush=True)

    print(
        f"4) Local-Only Excluded (NOT uploaded anywhere): "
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
        description="Classify and publish Cinemist DI Screening Studio to Cloudflare R2 + D1 + Workers via cf CLI"
    )
    parser.add_argument("library", help="Film library root directory (or single issue folder)")
    parser.add_argument("--bucket", default=None, help="R2 bucket name (overrides .cf-publish.json)")
    parser.add_argument("--cdn-base", default=None, help="Public R2 CDN origin, e.g. https://cdn.example.com")
    parser.add_argument("--worker-name", default=None, help="Cloudflare Worker name (default: cinemist)")
    parser.add_argument("--domain", default=None, help="Custom domain for Worker, e.g. studio.example.com")
    parser.add_argument("--prefix", default=None, help="R2 object key prefix (default: films)")
    parser.add_argument("--d1-name", default=None, help="D1 database name (default: cinemist)")
    parser.add_argument("--d1-id", default=None, help="D1 database UUID (overrides .cf-publish.json)")
    parser.add_argument("--only-mastered", action="store_true", help="Publish only mastered issues (issue.status == 'mastered')")
    parser.add_argument("--include-wip", action="store_true", help="Include WIP issues even when .cf-publish.json sets only_mastered=true")
    parser.add_argument("--dry-run", action="store_true", help="Classify, check migrations, build, and run cf deploy --dry-run (no remote writes)")
    parser.add_argument("--skip-r2", action="store_true", help="Skip R2 media upload")
    parser.add_argument("--skip-d1", action="store_true", help="Skip D1 migrations & issue upserts")
    parser.add_argument("--skip-worker", action="store_true", help="Skip Worker build & deploy")
    parser.add_argument("--force-r2", action="store_true", help="Re-upload all R2 media, ignoring SHA-256 sync cache")
    parser.add_argument("--force-d1", action="store_true", help="Re-upsert all D1 rows, ignoring SHA-256 sync cache")
    parser.add_argument("--no-thumbs", action="store_true", help="Skip generating responsive WebP thumbnails")
    parser.add_argument("--prune-d1", action="store_true", help="Delete D1 issue rows absent from this library directory")
    parser.add_argument("--skip-validate", action="store_true", help="Skip validate_issue.py gate before publishing")
    parser.add_argument("--concurrency", type=int, default=2, help="Parallel R2 uploads via cf CLI (default: 2)")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON report")
    args = parser.parse_args()

    library_root = Path(args.library).expanduser().resolve()
    local_cfg = load_local_config(library_root)

    worker_name = (args.worker_name or os.environ.get("MOVIE_WORKER_NAME") or local_cfg.get("worker_name") or "cinemist").strip()
    domain = (args.domain if args.domain is not None else os.environ.get("MOVIE_WORKER_DOMAIN", local_cfg.get("domain", ""))).strip()
    r2_bucket = (args.bucket or os.environ.get("MOVIE_R2_BUCKET") or local_cfg.get("r2_bucket") or "").strip()
    cdn_base = (args.cdn_base or os.environ.get("MOVIE_CDN_BASE") or local_cfg.get("cdn_base") or "").strip()
    r2_prefix = (args.prefix if args.prefix is not None else os.environ.get("MOVIE_R2_PREFIX", local_cfg.get("r2_prefix", "films"))).strip()
    d1_name = (args.d1_name or os.environ.get("MOVIE_D1_NAME") or local_cfg.get("d1_name") or "cinemist").strip()
    d1_id = (args.d1_id or os.environ.get("MOVIE_D1_ID") or local_cfg.get("d1_id") or "").strip()
    only_mastered = False if args.include_wip else (True if args.only_mastered else bool(local_cfg.get("only_mastered", False)))

    if not cdn_base:
        raise SystemExit("ERROR: --cdn-base (or cdn_base in .cf-publish.json) is required, e.g. https://cdn.example.com")
    if not args.skip_r2 and not r2_bucket:
        raise SystemExit("ERROR: --bucket (or r2_bucket in .cf-publish.json) is required unless --skip-r2 is set")
    if (not args.skip_d1 or not args.skip_worker) and not d1_id:
        raise SystemExit("ERROR: --d1-id (or d1_id in .cf-publish.json) is required unless both --skip-d1 and --skip-worker are set")

    if not args.skip_validate:
        selected_dirs, skipped_wip = select_issue_dirs(library_root, only_mastered=only_mastered)
        if not selected_dirs:
            msg = (
                f"ERROR: No mastered issues found in {library_root} (skipped {len(skipped_wip)} WIP issue(s))."
                if only_mastered and skipped_wip
                else f"ERROR: No project.json found in {library_root} or its immediate subdirectories."
            )
            raise SystemExit(msg)
        results = [validate_issue(d, skip_media=False, probe_media=True) for d in selected_dirs]
        lib_errors: list[str] = []
        seen_ids: dict[str, str] = {}
        seen_nums: dict[str, str] = {}
        for item in results:
            iid = item.get("id")
            if iid:
                if iid in seen_ids:
                    lib_errors.append(f"Duplicate issue id {iid!r} in {seen_ids[iid]} and {item['issue_dir']}")
                seen_ids[iid] = item["issue_dir"]
            inum = item.get("issue_number")
            if inum:
                if inum in seen_nums:
                    lib_errors.append(f"Duplicate issue.number {inum!r} in {seen_nums[inum]} and {item['issue_dir']}")
                seen_nums[inum] = item["issue_dir"]
        if lib_errors or not all(item["ok"] for item in results):
            print("ERROR: Library failed validate_issue.py gate; fix errors before publishing:", file=sys.stderr)
            for err in lib_errors:
                print(f"  [LIBRARY] {err}", file=sys.stderr)
            for item in results:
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
        d1_name=d1_name,
        d1_id=d1_id,
        force_r2=args.force_r2,
        force_d1=args.force_d1,
        generate_thumbs=not args.no_thumbs,
        only_mastered=only_mastered,
    )

    if not args.as_json:
        print_plan_report(
            plan,
            dry_run=args.dry_run,
            skip_r2=args.skip_r2,
            skip_d1=args.skip_d1,
            skip_worker=args.skip_worker,
        )

    cf_bin = get_pinned_cf_bin()

    r2_result: dict[str, Any] = {"skipped_stage": args.skip_r2}
    if not args.skip_r2:
        r2_result = upload_r2_items(plan, cf_bin, dry_run=args.dry_run, concurrency=args.concurrency)
        if not args.as_json:
            if args.dry_run:
                print(f"[R2 DRY-RUN] Would upload {r2_result['would_upload']} file(s), skip {r2_result['skipped']} cached.", flush=True)
            else:
                print(f"[R2 DONE] Uploaded {r2_result['uploaded']} file(s), skipped {r2_result['skipped']} cached.", flush=True)

    d1_result: dict[str, Any] = {"skipped_stage": args.skip_d1}
    if not args.skip_d1:
        d1_result = sync_d1_records(plan, cf_bin, dry_run=args.dry_run, prune_d1=args.prune_d1)
        if not args.as_json:
            if args.dry_run:
                print(f"[D1 DRY-RUN] Would apply pending migrations and upsert {d1_result['would_upsert']} issue(s), skip {d1_result['skipped']} cached.", flush=True)
            else:
                print(f"[D1 DONE] Applied migrations & upserted {d1_result['upserted']} issue(s), skipped {d1_result['skipped']} cached.", flush=True)

    worker_result: dict[str, Any] = {"skipped_stage": args.skip_worker}
    if not args.skip_worker:
        worker_result = build_and_deploy_worker(plan, cf_bin, dry_run=args.dry_run)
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
                    "d1_name": plan.d1_name,
                    "d1_id": plan.d1_id,
                    "issues_count": plan.issues_count,
                    "skipped_issues": plan.skipped_issues,
                    "r2_items": [asdict(i) for i in plan.r2_items],
                    "d1_records": [
                        {k: v for k, v in asdict(r).items() if k not in {"summary_json", "detail_json"}}
                        for r in plan.d1_records
                    ],
                    "excluded_items": [asdict(i) for i in plan.excluded_items],
                    "r2_result": r2_result,
                    "d1_result": d1_result,
                    "worker_result": worker_result,
                },
                ensure_ascii=False,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
