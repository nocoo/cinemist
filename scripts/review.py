#!/usr/bin/env python3.11
"""Next-Gen Cinema DI Screening Room Review Workbench (WE3-GRID Industrial VI Aesthetic).

Zero-dependency standalone HTML generator for Movie Maker semi-auto production gates.
Builds 5 linked, lookback-capable stage workbenches:
  01_storyboard.html  - Script, visual LUT palette, cast/score arc & editable shot deck
  02_keyframes.html   - Calibrated 16:9 hero monitor + optical grid overlay + asset rail
  03_clips.html       - Theatrical sequential filmstrip deck + per-shot video & ref lookback
  04_roughcut.html    - Master DI screening console + solo audio stem rack + 3:4 cover & QA
  05_delivery.html    - Final HD master archive, broadcast specs & sanitized model ledger

Usage:
  python3.11 scripts/review.py storyboard project.json -o review/01_storyboard.html
  python3.11 scripts/review.py all project.json -o review/
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import os
from pathlib import Path
from typing import Any

STAGES = ("storyboard", "keyframes", "clips", "cut", "delivery")

STAGE_FILES = {
    "storyboard": "01_storyboard.html",
    "keyframes": "02_keyframes.html",
    "clips": "03_clips.html",
    "cut": "04_roughcut.html",
    "delivery": "05_delivery.html",
}

STAGE_META = {
    "storyboard": {
        "num": "01",
        "code": "SCRIPT // GRID",
        "label": "故事分镜",
        "title": "故事、剧本与分镜审阅",
        "subtitle": "锁定全片戏剧变化、色板锚点、运镜节奏与声音蓝图 · 逐镜修订后推进至母图工位",
        "decisions": [
            ("approve", "通过", "ok"),
            ("revise", "修订", "warn"),
            ("drop", "删镜", "bad"),
            ("hold", "待定", "info"),
        ],
    },
    "keyframes": {
        "num": "02",
        "code": "ANCHOR // LOOKDEV",
        "label": "母图定妆",
        "title": "母图与分镜定妆审阅",
        "subtitle": "DI 监看台逐帧核验角色骨相、场景透视与关键帧字形 · 支持光学构图线与全屏灯箱",
        "decisions": [
            ("approve", "锁定", "ok"),
            ("tweak", "微调重绘", "warn"),
            ("reframe", "换构图", "bad"),
            ("hold", "待定", "info"),
        ],
    },
    "clips": {
        "num": "03",
        "code": "DAILIES // REEL",
        "label": "动态样片",
        "title": "分镜动态样片审片室",
        "subtitle": "胶片时间轴连续串播 + 逐镜音画核检 · 可直接对比母图、调整入出点与重抽标记",
        "decisions": [
            ("approve", "过检", "ok"),
            ("trim", "改剪点", "info"),
            ("reshoot", "重抽", "bad"),
            ("audio", "调拟音", "warn"),
        ],
    },
    "cut": {
        "num": "04",
        "code": "MASTER // DI MIX",
        "label": "精剪配乐",
        "title": "精剪母带、配乐与包装总审",
        "subtitle": "全片 24fps 成片监看、无损音频分轨互斥单听、3:4 海报封面与 4×4 QA 联系表核验",
        "decisions": [
            ("approve", "锁定母带", "ok"),
            ("recut", "局部重剪", "warn"),
            ("remix", "调混音", "info"),
            ("repack", "换封面/尾卡", "bad"),
        ],
    },
    "delivery": {
        "num": "05",
        "code": "ARCHIVE // FINAL",
        "label": "高清交付",
        "title": "高清母带与归档交付台",
        "subtitle": "最终成片技术规格、EBU R128 广播响度、全片联系表与可重剪资产总览",
        "decisions": [
            ("accept", "验收归档", "ok"),
            ("followup", "后续精修", "warn"),
        ],
    },
}


def resolve_media_src(raw_path: str | None, project_dir: Path, out_dir: Path, inline_images: bool) -> str:
    if not raw_path:
        return ""
    p = Path(raw_path)
    if not p.is_absolute():
        p = (project_dir / p).resolve()
    if not p.exists():
        return raw_path
    if inline_images and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        mime = mimetypes.guess_type(p.name)[0] or "image/jpeg"
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{b64}"
    try:
        rel = os.path.relpath(p, out_dir.resolve())
        return rel.replace(os.sep, "/")
    except ValueError:
        return p.as_uri()


def prepare_payload(
    project: dict[str, Any],
    stage: str,
    project_dir: Path,
    out_dir: Path,
    inline_images: bool,
    available_stages: list[str],
) -> dict[str, Any]:
    data = json.loads(json.dumps(project))
    asset_src_map: dict[str, str] = {}
    for asset in data.get("assets", []):
        src = resolve_media_src(asset.get("file"), project_dir, out_dir, inline_images)
        asset["src"] = src
        if asset.get("id") and src:
            asset_src_map[asset["id"]] = src
    for shot in data.get("shots", []):
        shot["clip_src"] = resolve_media_src(shot.get("clip"), project_dir, out_dir, False)
        shot["hd_src"] = resolve_media_src(shot.get("hd_clip"), project_dir, out_dir, False)
        shot["keyframe_src"] = resolve_media_src(shot.get("keyframe"), project_dir, out_dir, inline_images)
        ref_previews = []
        for rid in shot.get("refs", []):
            if rid in asset_src_map:
                ref_previews.append({"id": rid, "src": asset_src_map[rid]})
        shot["ref_previews"] = ref_previews
    cut = data.get("cut") or {}
    if cut:
        cut["video_src"] = resolve_media_src(cut.get("video"), project_dir, out_dir, False)
        cut["cover_src"] = resolve_media_src(cut.get("cover"), project_dir, out_dir, inline_images)
        cut["qa_sheet_src"] = resolve_media_src(cut.get("qa_sheet"), project_dir, out_dir, inline_images)
        for stem in cut.get("stems", []):
            stem["src"] = resolve_media_src(stem.get("file"), project_dir, out_dir, False)
        data["cut"] = cut
    delivery = data.get("delivery") or {}
    if delivery:
        delivery["video_src"] = resolve_media_src(delivery.get("video") or cut.get("video"), project_dir, out_dir, False)
        delivery["cover_src"] = resolve_media_src(delivery.get("cover") or cut.get("cover"), project_dir, out_dir, inline_images)
        delivery["qa_sheet_src"] = resolve_media_src(delivery.get("qa_sheet") or cut.get("qa_sheet"), project_dir, out_dir, inline_images)
        data["delivery"] = delivery

    stage_links = []
    for st in STAGES:
        stage_links.append({
            "key": st,
            "num": STAGE_META[st]["num"],
            "code": STAGE_META[st]["code"],
            "label": STAGE_META[st]["label"],
            "file": STAGE_FILES[st],
            "available": st in available_stages or st == stage,
        })

    return {
        "stage": stage,
        "meta": STAGE_META[stage],
        "stages": stage_links,
        "project": data,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__PAGE_TITLE__</title>
<style>
:root {
  color-scheme: dark;
  --bg: #07090c;
  --bg-grid: rgba(130, 152, 178, 0.055);
  --surface: #0d1117;
  --surface-2: #121821;
  --surface-3: #18202c;
  --line: #212b38;
  --line-strong: #344356;
  --text: #edf1f5;
  --text-2: #a8b4c4;
  --muted: #6e7c8f;
  --signal: #ff5a1f;
  --signal-soft: rgba(255, 90, 31, 0.14);
  --cyan: #4cc9f0;
  --cyan-soft: rgba(76, 201, 240, 0.13);
  --ok: #22c55e;
  --ok-soft: rgba(34, 197, 94, 0.14);
  --bad: #ef4444;
  --bad-soft: rgba(239, 68, 68, 0.15);
  --amber: #e8a856;
  --amber-soft: rgba(232, 168, 86, 0.15);
  --ease: cubic-bezier(0.16, 1, 0.3, 1);
  --font-cond: "DIN Condensed", "DIN Alternate", "Bahnschrift", "Helvetica Neue Condensed Bold", "Arial Narrow", sans-serif;
  --font-serif: "Songti SC", "STSong", "Noto Serif CJK SC", "SimSun", Georgia, serif;
  --font-sans: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", sans-serif;
  --font-mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace;
}
[data-theme="light"] {
  color-scheme: light;
  --bg: #eceae2;
  --bg-grid: rgba(20, 26, 34, 0.055);
  --surface: #f7f6f1;
  --surface-2: #efede6;
  --surface-3: #e5e2d8;
  --line: #cfcabe;
  --line-strong: #a7a194;
  --text: #12161d;
  --text-2: #3c4654;
  --muted: #67707d;
  --signal: #d9410b;
  --signal-soft: rgba(217, 65, 11, 0.11);
  --cyan: #0b7ea8;
  --cyan-soft: rgba(11, 126, 168, 0.11);
  --ok: #15803d;
  --ok-soft: rgba(21, 128, 61, 0.11);
  --bad: #c42828;
  --bad-soft: rgba(196, 40, 40, 0.11);
  --amber: #a86414;
  --amber-soft: rgba(168, 100, 20, 0.12);
}

*, *::before, *::after { box-sizing: border-box; }
::selection { background: var(--signal); color: #fff; }
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: var(--bg); }
::-webkit-scrollbar-thumb { background: var(--line-strong); border-radius: 1px; }

html, body { margin: 0; padding: 0; }
body {
  background-color: var(--bg);
  background-image:
    linear-gradient(to right, var(--bg-grid) 1px, transparent 1px),
    linear-gradient(to bottom, var(--bg-grid) 1px, transparent 1px);
  background-size: 40px 40px;
  color: var(--text);
  font-family: var(--font-sans);
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
  overflow-x: hidden;
}

.tnum { font-variant-numeric: tabular-nums; }
.cond { font-family: var(--font-cond); letter-spacing: 0.05em; text-transform: uppercase; }
.mono { font-family: var(--font-mono); font-variant-numeric: tabular-nums; }

/* Animations */
@keyframes revealUp {
  from { opacity: 0; transform: translateY(14px); }
  to { opacity: 1; transform: translateY(0); }
}
@keyframes scanPulse {
  0%, 100% { opacity: 0.45; }
  50% { opacity: 1; }
}
@keyframes barEq {
  0%, 100% { transform: scaleY(0.25); }
  50% { transform: scaleY(1); }
}
@keyframes fadeScale {
  from { opacity: 0; transform: scale(0.975); }
  to { opacity: 1; transform: scale(1); }
}
.reveal { animation: revealUp 0.55s var(--ease) both; }

/* Top Screening Console Bar */
.console-top {
  position: sticky;
  top: 0;
  z-index: 60;
  background: color-mix(in srgb, var(--bg) 92%, transparent);
  backdrop-filter: blur(14px);
  border-bottom: 1px solid var(--line);
}
.telemetry-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 6px 24px;
  border-bottom: 1px solid var(--line);
  background: var(--surface);
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
}
.tele-group { display: flex; align-items: center; gap: 14px; min-width: 0; }
.tele-item { display: inline-flex; align-items: center; gap: 6px; min-width: 0; }
#teleModels { max-width: 310px; overflow: hidden; text-overflow: ellipsis; display: inline-block; vertical-align: bottom; }
.tele-item b { color: var(--text-2); font-weight: 600; }
.live-dot {
  width: 7px; height: 7px; border-radius: 50%;
  background: var(--signal);
  box-shadow: 0 0 8px var(--signal);
  animation: scanPulse 2.2s ease-in-out infinite;
}

.nav-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 9px 24px;
  flex-wrap: nowrap;
}
.brand-block { display: flex; align-items: center; gap: 12px; min-width: 0; }
.stage-index {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  flex-shrink: 0;
  border: 1px solid var(--signal);
  background: var(--signal-soft);
  position: relative;
}
.stage-index::before, .stage-index::after {
  content: "";
  position: absolute;
  width: 6px;
  height: 6px;
  border-color: var(--signal);
  border-style: solid;
}
.stage-index::before { top: -1px; left: -1px; border-width: 2px 0 0 2px; }
.stage-index::after { bottom: -1px; right: -1px; border-width: 0 2px 2px 0; }
.stage-index span {
  font-family: var(--font-cond);
  font-size: 22px;
  line-height: 1;
  font-weight: 700;
  color: var(--signal);
}
.film-title-row { display: flex; align-items: baseline; gap: 8px; white-space: nowrap; }
.film-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--text);
}
.stage-name {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-2);
}
.stage-sub { font-size: 11px; color: var(--muted); margin-top: 1px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 460px; }

/* 5-Stage Conduit Pipeline */
.conduit {
  display: flex;
  align-items: stretch;
  gap: 2px;
  background: var(--line);
  border: 1px solid var(--line);
  flex-shrink: 0;
}
.conduit-step {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 11px;
  background: var(--surface);
  color: var(--muted);
  text-decoration: none;
  font-size: 11.5px;
  white-space: nowrap;
  position: relative;
  transition: background 0.2s var(--ease), color 0.2s var(--ease);
}
.tele-btn {
  border: 1px solid var(--line-strong);
  background: var(--surface-2);
  color: var(--text-2);
  font: 600 10.5px/1 var(--font-mono);
  padding: 3px 8px;
  cursor: pointer;
  border-radius: 1px;
  transition: border-color 0.16s var(--ease), color 0.16s var(--ease);
}
.tele-btn:hover { border-color: var(--signal); color: var(--text); }
.brief-fold {
  margin-bottom: 16px;
  border: 1px solid var(--line);
  background: var(--surface);
}
.brief-fold > summary {
  list-style: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 8px 16px;
  cursor: pointer;
  font-size: 12px;
  color: var(--text-2);
  user-select: none;
}
.brief-fold > summary::-webkit-details-marker { display: none; }
.brief-fold[open] > summary { border-bottom: 1px solid var(--line); }
.brief-fold .brief-matrix { border: none; margin: 0; }
.mini-swatches { display: inline-flex; align-items: center; gap: 6px; }
.mini-swatch { width: 14px; height: 10px; border: 1px solid rgba(255,255,255,0.22); display: inline-block; }
.conduit-step:hover:not(.locked) {
  background: var(--surface-3);
  color: var(--text);
}
.conduit-step.active {
  background: var(--surface-3);
  color: var(--text);
}
.conduit-step.active::after {
  content: "";
  position: absolute;
  left: 0; right: 0; bottom: 0;
  height: 2px;
  background: var(--signal);
}
.conduit-step.locked {
  opacity: 0.42;
  pointer-events: none;
  cursor: not-allowed;
}
.conduit-num {
  font-family: var(--font-cond);
  font-size: 15px;
  font-weight: 700;
  color: var(--muted);
}
.conduit-step.active .conduit-num { color: var(--signal); }
.conduit-step.done .conduit-num { color: var(--ok); }
.conduit-badge {
  font-family: var(--font-mono);
  font-size: 10px;
  padding: 1px 5px;
  border: 1px solid var(--line-strong);
  color: var(--muted);
}
.conduit-step.done .conduit-badge { border-color: var(--ok); color: var(--ok); }
.conduit-step.active .conduit-badge { border-color: var(--signal); color: var(--signal); }

/* Buttons & Controls */
.ctrl-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  border: 1px solid var(--line-strong);
  background: var(--surface-2);
  color: var(--text);
  font: 600 12px/1 var(--font-sans);
  padding: 9px 13px;
  border-radius: 2px;
  cursor: pointer;
  text-decoration: none;
  transition: border-color 0.18s var(--ease), background 0.18s var(--ease), transform 0.12s var(--ease);
}
.btn svg { width: 14px; height: 14px; stroke: currentColor; fill: none; stroke-width: 1.7; stroke-linecap: square; }
.btn:hover { border-color: var(--text-2); background: var(--surface-3); }
.btn:active { transform: translateY(1px); }
.btn-signal {
  background: var(--signal);
  border-color: var(--signal);
  color: #fff;
}
.btn-signal:hover { background: color-mix(in srgb, var(--signal) 88%, #fff); border-color: var(--signal); }
.btn-ghost { background: transparent; border-color: var(--line); color: var(--text-2); }
.btn[aria-disabled="true"] { opacity: 0.36; pointer-events: none; }

/* Main Architectural Grid Shell */
.workspace {
  max-width: 1440px;
  margin: 0 auto;
  padding: 22px 24px 124px;
}

/* Precision Panel with Optional L-Corner Ticks */
.module-box {
  background: var(--surface);
  border: 1px solid var(--line);
  position: relative;
}
.corners::before, .corners::after {
  content: "";
  position: absolute;
  width: 10px; height: 10px;
  border-color: var(--line-strong);
  border-style: solid;
  pointer-events: none;
  transition: border-color 0.25s var(--ease), width 0.25s var(--ease), height 0.25s var(--ease);
}
.corners::before { top: -1px; left: -1px; border-width: 2px 0 0 2px; }
.corners::after { bottom: -1px; right: -1px; border-width: 0 2px 2px 0; }
.corners:hover::before, .corners:hover::after { border-color: var(--signal); width: 14px; height: 14px; }

/* Spec Matrix Header */
.brief-matrix {
  display: grid;
  grid-template-columns: 1.5fr 1fr 1fr;
  gap: 1px;
  background: var(--line);
  border: 1px solid var(--line);
  margin-bottom: 22px;
}
.brief-cell {
  background: var(--surface);
  padding: 15px 18px;
}
.cell-label {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-family: var(--font-cond);
  font-size: 13px;
  letter-spacing: 0.09em;
  color: var(--muted);
  margin-bottom: 8px;
  border-bottom: 1px solid var(--line);
  padding-bottom: 5px;
}
.cell-label code { font-family: var(--font-mono); font-size: 10.5px; color: var(--cyan); }
.logline-text { font-size: 13.5px; color: var(--text); margin: 0 0 10px; }
.chip-row { display: flex; flex-wrap: wrap; gap: 6px; }
.chip {
  font-family: var(--font-mono);
  font-size: 11px;
  padding: 3px 8px;
  border: 1px solid var(--line);
  background: var(--surface-2);
  color: var(--text-2);
}
.lut-row { display: grid; gap: 7px; }
.lut-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 5px 8px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  font-size: 12px;
}
.lut-left { display: flex; align-items: center; gap: 8px; }
.lut-chip { width: 18px; height: 12px; border: 1px solid rgba(255,255,255,0.22); }

/* Optical Screening Monitor (Stage 02 / 03 / 04 / 05) */
.monitor-shell {
  display: grid;
  grid-template-columns: minmax(440px, 1.65fr) minmax(300px, 1fr);
  gap: 1px;
  background: var(--line);
  border: 1px solid var(--line);
  margin-bottom: 22px;
}
.monitor-stage {
  background: #040507;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.monitor-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}
.viewport-frame {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 9;
  background: #000;
  border: 1px solid var(--line-strong);
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}
.viewport-frame img, .viewport-frame video {
  width: 100%;
  height: 100%;
  object-fit: contain;
  display: block;
}
.viewport-frame img { cursor: zoom-in; }

/* Toggleable Optical Guide Overlay (WE3 3x3 + 2.39:1 Cinemascope) */
.optical-guide {
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: 0;
  transition: opacity 0.25s var(--ease);
}
.optical-guide.on { opacity: 1; }
.optical-guide .g-thirds {
  position: absolute; inset: 0;
  background-image:
    linear-gradient(to right, transparent 33.2%, rgba(76,201,240,0.28) 33.3%, transparent 33.4%, transparent 66.5%, rgba(76,201,240,0.28) 66.6%, transparent 66.7%),
    linear-gradient(to bottom, transparent 33.2%, rgba(76,201,240,0.28) 33.3%, transparent 33.4%, transparent 66.5%, rgba(76,201,240,0.28) 66.6%, transparent 66.7%);
}
.optical-guide .g-scope {
  position: absolute; left: 0; right: 0; top: 12.2%; bottom: 12.2%;
  border-top: 1px dashed rgba(255,90,31,0.55);
  border-bottom: 1px dashed rgba(255,90,31,0.55);
}
.optical-guide .g-cross {
  position: absolute; left: 50%; top: 50%; width: 28px; height: 28px;
  transform: translate(-50%, -50%);
}
.optical-guide .g-cross::before, .optical-guide .g-cross::after {
  content: ""; position: absolute; background: rgba(255,90,31,0.7);
}
.optical-guide .g-cross::before { left: 13px; top: 0; width: 1px; height: 28px; }
.optical-guide .g-cross::after { top: 13px; left: 0; height: 1px; width: 28px; }

/* Proportional Filmstrip Timeline (Stage 03) */
.filmstrip {
  display: flex;
  gap: 2px;
  background: var(--line);
  padding: 2px;
  border: 1px solid var(--line);
}
.fs-cell {
  height: 30px;
  background: var(--surface-2);
  border: none;
  color: var(--text-2);
  font-family: var(--font-mono);
  font-size: 10px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;
  transition: background 0.18s var(--ease), color 0.18s var(--ease);
}
.fs-cell:hover { background: var(--surface-3); color: var(--text); }
.fs-cell.active { background: var(--signal); color: #fff; font-weight: 700; }
.fs-cell[data-st="approve"]:not(.active) { background: var(--ok-soft); color: var(--ok); }
.fs-cell[data-st="trim"]:not(.active) { background: var(--cyan-soft); color: var(--cyan); }
.fs-cell[data-st="audio"]:not(.active) { background: var(--amber-soft); color: var(--amber); }
.fs-cell[data-st="reshoot"]:not(.active) { background: var(--bad-soft); color: var(--bad); }

.monitor-side {
  background: var(--surface);
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 620px;
  overflow-y: auto;
}

/* Cards & Grid */
.module-grid {
  display: grid;
  gap: 16px;
}
.module-grid.cols-1 { grid-template-columns: 1fr; }
.module-grid.cols-2 { grid-template-columns: repeat(auto-fit, minmax(560px, 1fr)); }
.module-grid.cols-3 { grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); }

.shot-card {
  background: var(--surface);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  position: relative;
  transition: border-color 0.2s var(--ease), transform 0.2s var(--ease);
}
.shot-card:hover { border-color: var(--line-strong); }
.shot-card[data-decision="approve"], .shot-card[data-decision="accept"] { border-color: color-mix(in srgb, var(--ok) 65%, var(--line)); }
.shot-card[data-decision="revise"], .shot-card[data-decision="tweak"], .shot-card[data-decision="audio"], .shot-card[data-decision="recut"], .shot-card[data-decision="followup"] { border-color: color-mix(in srgb, var(--amber) 72%, var(--line)); }
.shot-card[data-decision="drop"], .shot-card[data-decision="reframe"], .shot-card[data-decision="reshoot"], .shot-card[data-decision="repack"] { border-color: color-mix(in srgb, var(--bad) 78%, var(--line)); }
.shot-card[data-decision="hold"], .shot-card[data-decision="trim"], .shot-card[data-decision="remix"] { border-color: color-mix(in srgb, var(--cyan) 72%, var(--line)); }

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 14px;
  background: var(--surface-2);
  border-bottom: 1px solid var(--line);
}
.card-id-wrap { display: flex; align-items: center; gap: 10px; }
.card-code {
  font-family: var(--font-cond);
  font-size: 17px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--signal);
}
.card-title { font-size: 14px; font-weight: 700; color: var(--text); }
.card-tc { font-family: var(--font-mono); font-size: 11px; color: var(--muted); }
.card-body { padding: 14px; display: grid; gap: 11px; }

.media-wrap {
  position: relative;
  aspect-ratio: 16 / 9;
  background: #030406;
  border: 1px solid var(--line);
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}
.media-wrap.portrait { aspect-ratio: 3 / 4; max-height: 490px; width: auto; margin: 0 auto; }
.media-wrap img, .media-wrap video { width: 100%; height: 100%; object-fit: contain; display: block; }
.media-wrap img { cursor: zoom-in; transition: transform 0.4s var(--ease); }
.media-wrap img:hover { transform: scale(1.018); }

/* Reference Lookback Strip inside Stage 03 */
.ref-strip {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 7px 10px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}
.ref-thumb {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 7px 3px 3px;
  border: 1px solid var(--line-strong);
  background: var(--surface);
  color: var(--text-2);
  font-family: var(--font-mono);
  font-size: 10.5px;
  cursor: zoom-in;
  transition: border-color 0.16s var(--ease);
}
.ref-thumb:hover { border-color: var(--cyan); color: var(--text); }
.ref-thumb img { width: 42px; height: 24px; object-fit: cover; display: block; }

/* Form Fields */
.field-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 8px;
}
.field label {
  display: block;
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--muted);
  margin-bottom: 4px;
  text-transform: uppercase;
}
.field input, .field textarea, .note-box {
  width: 100%;
  background: var(--surface-2);
  color: var(--text);
  border: 1px solid var(--line);
  border-radius: 2px;
  padding: 8px 10px;
  font: 13px/1.45 var(--font-sans);
  resize: vertical;
  transition: border-color 0.16s var(--ease), background 0.16s var(--ease);
}
.field input:focus, .field textarea:focus, .note-box:focus {
  outline: none;
  border-color: var(--signal);
  background: var(--surface-3);
}

/* Decision Dock */
.dock {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: 1fr;
  gap: 4px;
  padding-top: 8px;
  border-top: 1px solid var(--line);
}
.dec-btn {
  padding: 8px 8px;
  border: 1px solid var(--line);
  background: var(--surface-2);
  color: var(--muted);
  font: 600 12px/1 var(--font-sans);
  cursor: pointer;
  border-radius: 2px;
  transition: all 0.16s var(--ease);
}
.dec-btn:hover { border-color: var(--line-strong); color: var(--text); }
.dec-btn.active[data-tone="ok"] { background: var(--ok-soft); border-color: var(--ok); color: var(--ok); }
.dec-btn.active[data-tone="warn"] { background: var(--amber-soft); border-color: var(--amber); color: var(--amber); }
.dec-btn.active[data-tone="bad"] { background: var(--bad-soft); border-color: var(--bad); color: var(--bad); }
.dec-btn.active[data-tone="info"] { background: var(--cyan-soft); border-color: var(--cyan); color: var(--cyan); }

/* Audio Stems Rack (Stage 04) */
.stem-rack { display: grid; gap: 10px; }
.stem-card {
  padding: 12px 14px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  display: grid;
  gap: 8px;
  transition: border-color 0.2s var(--ease);
}
.stem-card.playing { border-color: var(--cyan); background: color-mix(in srgb, var(--cyan-soft) 50%, var(--surface-2)); }
.stem-top { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.eq-bars { display: inline-flex; align-items: flex-end; gap: 2px; height: 14px; opacity: 0.28; }
.stem-card.playing .eq-bars { opacity: 1; }
.eq-bars i {
  display: block; width: 3px; height: 100%; background: var(--cyan);
  transform-origin: bottom;
}
.stem-card.playing .eq-bars i:nth-child(1) { animation: barEq 0.55s ease-in-out infinite; }
.stem-card.playing .eq-bars i:nth-child(2) { animation: barEq 0.42s ease-in-out 0.1s infinite; }
.stem-card.playing .eq-bars i:nth-child(3) { animation: barEq 0.64s ease-in-out 0.2s infinite; }
.eq-bars i:nth-child(4) { animation: barEq 0.48s ease-in-out 0.05s infinite; }
.stem-card audio { width: 100%; height: 34px; }

/* Prompt Disclosure */
details.prompt-disc {
  border: 1px solid var(--line);
  background: var(--surface-2);
  padding: 7px 11px;
}
details.prompt-disc summary {
  cursor: pointer;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--muted);
}
pre.prompt-pre {
  margin: 8px 0 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--text-2);
  line-height: 1.5;
}

/* Rail List in Monitor Side */
.rail-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px;
  border: 1px solid var(--line);
  background: var(--surface-2);
  cursor: pointer;
  transition: border-color 0.15s var(--ease), background 0.15s var(--ease);
}
.rail-item:hover { border-color: var(--line-strong); background: var(--surface-3); }
.rail-item.active { border-color: var(--signal); background: var(--signal-soft); }
.rail-thumb { width: 64px; height: 36px; object-fit: cover; background: #000; border: 1px solid var(--line); flex-shrink: 0; }
.rail-info { min-width: 0; flex: 1; }
.rail-id { font-family: var(--font-cond); font-size: 14px; font-weight: 700; color: var(--text); }
.rail-sub { font-size: 11.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

/* Global Notes Box */
.global-panel {
  margin-top: 24px;
  padding: 16px 18px;
  background: var(--surface);
  border: 1px solid var(--line);
}

/* Bottom Stage Transition Dock */
.gate-dock {
  position: fixed;
  left: 0; right: 0; bottom: 0;
  z-index: 55;
  background: color-mix(in srgb, var(--bg) 94%, transparent);
  backdrop-filter: blur(14px);
  border-top: 1px solid var(--line-strong);
  padding: 12px 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.gate-center { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.kbd-hint {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--muted);
}
.kbd {
  display: inline-block;
  padding: 1px 5px;
  border: 1px solid var(--line-strong);
  background: var(--surface-2);
  color: var(--text-2);
  font-size: 10px;
}

/* Fullscreen Cinema Lightbox */
.lightbox {
  position: fixed;
  inset: 0;
  z-index: 100;
  background: rgba(3, 5, 8, 0.94);
  backdrop-filter: blur(10px);
  display: none;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 28px;
}
.lightbox.open { display: flex; animation: fadeScale 0.22s var(--ease); }
.lightbox-frame {
  position: relative;
  max-width: 92vw;
  max-height: 82vh;
  border: 1px solid var(--line-strong);
  background: #000;
}
.lightbox-frame img { max-width: 92vw; max-height: 82vh; display: block; object-fit: contain; }
.lightbox-bar {
  margin-top: 14px;
  display: flex;
  align-items: center;
  gap: 18px;
  color: #e2e8f0;
  font-size: 13px;
}

.toast {
  position: fixed;
  bottom: 76px;
  right: 24px;
  z-index: 95;
  padding: 11px 16px;
  background: var(--signal);
  color: #fff;
  font-size: 13px;
  font-weight: 600;
  border: 1px solid rgba(255,255,255,0.22);
  opacity: 0;
  transform: translateY(10px);
  pointer-events: none;
  transition: opacity 0.2s var(--ease), transform 0.2s var(--ease);
}
.toast.show { opacity: 1; transform: translateY(0); }

@media (max-width: 1160px) {
  .nav-bar { flex-wrap: wrap; }
}
@media (max-width: 980px) {
  .brief-matrix, .monitor-shell, .module-grid.cols-2 { grid-template-columns: 1fr; }
  .conduit { width: 100%; overflow-x: auto; }
  .kbd-hint { display: none; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
</style>
</head>
<body>

<header class="console-top">
  <div class="telemetry-strip mono">
    <div class="tele-group">
      <span class="tele-item"><span class="live-dot"></span><b>DI SCREENING ROOM</b></span>
      <span class="tele-item" id="teleModule"></span>
      <span class="tele-item" id="teleSpec"></span>
    </div>
    <div class="tele-group">
      <span class="tele-item" id="teleProgress"></span>
      <span class="tele-item" id="teleModels"></span>
      <button class="tele-btn" id="themeBtn" type="button">DARK / BLUEPRINT</button>
    </div>
  </div>
  <div class="nav-bar">
    <div class="brand-block">
      <div class="stage-index"><span id="stageNum"></span></div>
      <div>
        <div class="film-title-row">
          <h1 class="film-title" id="filmTitle"></h1>
          <span class="stage-name" id="stageTitle"></span>
        </div>
        <div class="stage-sub" id="stageSub"></div>
      </div>
    </div>
    <nav class="conduit" id="conduitNav" aria-label="审片阶段导航"></nav>
  </div>
</header>

<main class="workspace">
  <section id="briefSlot" class="reveal"></section>
  <section id="stageWorkspace"></section>
  <section class="global-panel reveal">
    <div class="cell-label">
      <span>DIRECTOR NOTES // 本关整片补充指令</span>
      <code>LOCALSTORAGE AUTO-SYNC</code>
    </div>
    <textarea class="note-box" id="globalNote" rows="3" placeholder="写下整体节奏、光色、配乐或放行指令（例如：除标注镜头外其余全部锁定，直接进入下一关）"></textarea>
  </section>
</main>

<footer class="gate-dock">
  <div class="ctrl-row">
    <a class="btn" id="prevGateBtn" href="#">
      <svg viewBox="0 0 16 16"><path d="M10 3L5 8l5 5"/></svg><span id="prevGateLbl">回看上一关</span>
    </a>
    <span class="kbd-hint" id="kbdHint"></span>
  </div>
  <div class="gate-center">
    <button class="btn btn-ghost" id="approveAllBtn" type="button">
      <svg viewBox="0 0 16 16"><path d="M2.5 8.5l3.5 3.5 7.5-8"/></svg>未标项全通过
    </button>
    <button class="btn" id="copyAllBtn" type="button">
      <svg viewBox="0 0 16 16"><rect x="3" y="3" width="10" height="10"/><path d="M6 1h8v8"/></svg>复制跨关总审阅
    </button>
    <button class="btn btn-signal" id="copyBtn" type="button">
      <svg viewBox="0 0 16 16"><path d="M5 3H3v10h10v-2M7 2h7v7M7 9l7-7"/></svg>一键复制本关审阅反馈
    </button>
    <a class="btn" id="nextGateBtn" href="#">
      <span id="nextGateLbl">进入下一关</span><svg viewBox="0 0 16 16"><path d="M6 3l5 5-5 5"/></svg>
    </a>
  </div>
</footer>

<div class="lightbox" id="lightbox" role="dialog" aria-modal="true">
  <div class="lightbox-frame corners"><img id="lbImg" alt=""></div>
  <div class="lightbox-bar mono">
    <span id="lbCap"></span>
    <button class="btn btn-ghost" id="lbClose" type="button">ESC 关闭</button>
  </div>
</div>
<div class="toast" id="toast"></div>

<script id="mm-data" type="application/json">__JSON_DATA__</script>
<script>
(() => {
  const DATA = JSON.parse(document.getElementById("mm-data").textContent);
  const { stage, meta, stages, project } = DATA;
  const projKey = project.id || project.title || "film";
  const keyFor = (st) => `movie-maker-v2:${projKey}:${st}`;
  const loadState = (st) => {
    try {
      const s = JSON.parse(localStorage.getItem(keyFor(st)) || "{}");
      return { items: s.items || {}, edits: s.edits || {}, globalNote: s.globalNote || "" };
    } catch { return { items: {}, edits: {}, globalNote: "" }; }
  };

  const state = loadState(stage);
  const save = () => {
    localStorage.setItem(keyFor(stage), JSON.stringify(state));
    refreshTelemetry();
    renderConduit();
    if (stage === "clips") updateFilmstripColors();
  };

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const getItem = (id) => (state.items[id] = state.items[id] || { decision: "", note: "" });
  const getEdit = (id) => (state.edits[id] = state.edits[id] || {});
  const fmtTC = (sec) => {
    const s = Math.max(0, Number(sec) || 0);
    const mm = String(Math.floor(s / 60)).padStart(2, "0");
    const ss = String(Math.floor(s % 60)).padStart(2, "0");
    const ff = String(Math.floor((s % 1) * 24)).padStart(2, "0");
    return `00:${mm}:${ss}:${ff}`;
  };

  // Header & Telemetry
  document.getElementById("stageNum").textContent = meta.num;
  document.getElementById("filmTitle").textContent = project.title || "Movie Maker";
  document.getElementById("stageTitle").textContent = `· ${meta.title}`;
  document.getElementById("stageSub").textContent = meta.subtitle;

  const shotCount = (project.shots || []).length;
  const assetCount = (project.assets || []).length;
  document.getElementById("teleModule").innerHTML = `MODULE GRID: <b>${stage === "keyframes" ? `2×${Math.ceil(assetCount / 2)}` : `2×${Math.ceil(shotCount / 2)}`}</b> · STAGE <b>${meta.num}/05</b>`;
  document.getElementById("teleSpec").innerHTML = `FORMAT: <b>${esc(project.aspect || "16:9")} · 24.000 FPS · ${esc(project.duration_target || "90s")}</b>`;
  const modelList = Object.values(project.models || {})
    .filter(Boolean)
    .map((m) => String(m).replace(/\s*\([^)]*\)/g, ""))
    .join(" · ");
  document.getElementById("teleModels").innerHTML = modelList ? `ENGINE: <b>${esc(modelList)}</b>` : "";

  // Theme restore
  const savedTheme = localStorage.getItem("movie-maker-v2:theme");
  if (savedTheme) document.documentElement.dataset.theme = savedTheme;

  // Conduit Nav (5 Stages with Cross-Stage Lookback & Progress)
  const renderConduit = () => {
    const nav = document.getElementById("conduitNav");
    nav.innerHTML = stages.map((st) => {
      const stState = st.key === stage ? state : loadState(st.key);
      const count = Object.values(stState.items).filter((x) => x.decision).length;
      const expected = st.key === "keyframes" ? assetCount : (st.key === "storyboard" || st.key === "clips" ? shotCount : 4);
      const isDone = count > 0 && count >= expected && st.key !== stage;
      const cls = [
        "conduit-step",
        st.key === stage ? "active" : "",
        !st.available ? "locked" : "",
        isDone ? "done" : "",
      ].filter(Boolean).join(" ");
      const badge = !st.available ? "LOCKED" : (count ? `${count}/${expected}` : (st.key === stage ? "LIVE" : "VIEW"));
      return `<a class="${cls}" href="${esc(st.file)}" title="${st.available ? "点击切换审阅此阶段" : "尚未生成该阶段"}">
        <span class="conduit-num">${esc(st.num)}</span>
        <span>${esc(st.label)}</span>
        <span class="conduit-badge">${badge}</span>
      </a>`;
    }).join("");
  };

  // Prev / Next Gate Buttons
  const curIdx = stages.findIndex((s) => s.key === stage);
  const prevStage = curIdx > 0 ? stages[curIdx - 1] : null;
  const nextStage = curIdx < stages.length - 1 ? stages[curIdx + 1] : null;
  const prevBtn = document.getElementById("prevGateBtn");
  const nextBtn = document.getElementById("nextGateBtn");
  if (prevStage && prevStage.available) {
    prevBtn.href = prevStage.file;
    document.getElementById("prevGateLbl").textContent = `回看 ${prevStage.num} ${prevStage.label}`;
  } else {
    prevBtn.setAttribute("aria-disabled", "true");
  }
  if (nextStage && nextStage.available) {
    nextBtn.href = nextStage.file;
    document.getElementById("nextGateLbl").textContent = `进入 ${nextStage.num} ${nextStage.label}`;
  } else {
    nextBtn.setAttribute("aria-disabled", "true");
    document.getElementById("nextGateLbl").textContent = nextStage ? `下一关 ${nextStage.num} 待生成` : "已达终审交付";
  }

  // Brief Matrix (Expanded on Stage 01; Compact Collapsible LUT Strip on Stages 02-05 so 16:9 Monitor fills Fold 1!)
  const briefInner = `<div class="brief-matrix">
    <div class="brief-cell">
      <div class="cell-label"><span>NARRATIVE BRIEF // 故事与叙事</span><code>${esc(project.dialogue_mode || "CINEMA")}</code></div>
      <p class="logline-text">${esc(project.logline || project.intent || "")}</p>
      <div class="chip-row">
        <span class="chip">SHOTS: ${shotCount}</span>
        <span class="chip">ANCHORS: ${assetCount}</span>
        ${project.mode ? `<span class="chip">MODE: ${esc(project.mode.toUpperCase())}</span>` : ""}
      </div>
    </div>
    <div class="brief-cell">
      <div class="cell-label"><span>COLOR LUT // 全局视觉色板</span><code>CALIBRATED</code></div>
      <div class="lut-row">${(project.palette || []).map((c) => `
        <div class="lut-bar">
          <span class="lut-left"><span class="lut-chip" style="background:${esc(c.hex)}"></span><span>${esc(c.name)}</span></span>
          <span class="mono" style="font-size:11px;color:var(--muted);">${esc(c.hex)}</span>
        </div>`).join("")}
      </div>
    </div>
    <div class="brief-cell">
      <div class="cell-label"><span>AUDIO ARCHITECTURE // 声音与配乐</span><code>48KHZ · STEMS</code></div>
      <div style="font-size:12.5px;color:var(--text-2);">${esc(project.sound_design || "无 BGM 纯净环境拟音 + 整轨电影原声配乐")}</div>
    </div>
  </div>`;
  const briefSlot = document.getElementById("briefSlot");
  if (stage === "storyboard") {
    briefSlot.innerHTML = briefInner;
  } else {
    const swatches = (project.palette || []).map((c) => `<span class="mini-swatch" style="background:${esc(c.hex)}" title="${esc(c.name)} ${esc(c.hex)}"></span>`).join("");
    briefSlot.innerHTML = `<details class="brief-fold"><summary>
      <span><strong class="cond" style="color:var(--cyan);margin-right:8px;">BRIEF &amp; LUT</strong>${esc((project.logline || "").slice(0, 62))}${(project.logline || "").length > 62 ? "…" : ""}</span>
      <span class="mini-swatches">${swatches}<span class="mono" style="font-size:10.5px;color:var(--muted);margin-left:6px;">展开项目简报 ▾</span></span>
    </summary>${briefInner}</details>`;
  }

  const makeDock = (id) => {
    const cur = getItem(id).decision;
    return `<div class="dock">${meta.decisions.map(([val, lbl, tone]) =>
      `<button class="dec-btn ${cur === val ? "active" : ""}" data-id="${esc(id)}" data-val="${val}" data-tone="${tone}" type="button">${lbl}</button>`
    ).join("")}</div>`;
  };

  let trackedIds = [];
  const ws = document.getElementById("stageWorkspace");

  // =========================================================================
  // STAGE 01: STORYBOARD
  // =========================================================================
  if (stage === "storyboard") {
    const shots = project.shots || [];
    trackedIds = shots.map((s) => s.id);
    document.getElementById("kbdHint").innerHTML = `点击任意文本框直接改写分镜 · 改完点右侧一键复制`;
    ws.innerHTML = `<div class="module-grid cols-1">${shots.map((s, idx) => {
      const ed = getEdit(s.id);
      const st = getItem(s.id);
      return `<article class="shot-card corners reveal" style="animation-delay:${Math.min(idx * 35, 350)}ms" data-card="${esc(s.id)}" data-decision="${esc(st.decision)}">
        <div class="card-head">
          <div class="card-id-wrap">
            <span class="card-code">${esc(s.id)}</span>
            <span class="card-title">${esc(s.scene || `镜头 ${idx + 1}`)}</span>
          </div>
          <span class="card-tc">${esc(s.timecode || "")} · ${esc(s.duration || "")}S · ${esc(String(s.mode || "R2V").toUpperCase())}</span>
        </div>
        <div class="card-body">
          <div class="field-row">
            <div class="field"><label>时长 (SEC)</label><input class="mono" data-edit="${esc(s.id)}" data-field="duration" value="${esc(ed.duration ?? s.duration ?? "")}"></div>
            <div class="field"><label>景别 (SHOT SIZE)</label><input data-edit="${esc(s.id)}" data-field="shot_size" value="${esc(ed.shot_size ?? s.shot_size ?? "")}"></div>
            <div class="field"><label>运镜 (CAMERA MOVE)</label><input data-edit="${esc(s.id)}" data-field="camera" value="${esc(ed.camera ?? s.camera ?? "")}"></div>
          </div>
          <div class="field"><label>画面内容与动作（可直接编辑改写）</label><textarea rows="2" data-edit="${esc(s.id)}" data-field="action">${esc(ed.action ?? s.action ?? "")}</textarea></div>
          <div class="field-row">
            <div class="field"><label>光影与氛围 (LIGHTING)</label><textarea rows="2" data-edit="${esc(s.id)}" data-field="lighting">${esc(ed.lighting ?? s.lighting ?? "")}</textarea></div>
            <div class="field"><label>声音 / 台词 / 环境拟音 (AUDIO)</label><textarea rows="2" data-edit="${esc(s.id)}" data-field="audio">${esc(ed.audio ?? s.audio ?? "")}</textarea></div>
          </div>
          ${s.refs?.length ? `<div class="chip-row">${s.refs.map((r) => `<span class="chip">REF: ${esc(r)}</span>`).join("")}</div>` : ""}
          <input class="note-box" data-note="${esc(s.id)}" placeholder="本镜审阅备注（可选）..." value="${esc(st.note)}">
          ${makeDock(s.id)}
        </div>
      </article>`;
    }).join("")}</div>`;
  }

  // =========================================================================
  // STAGE 02: KEYFRAMES (Hero Calibrated Monitor + Optical Grid + Asset Grid)
  // =========================================================================
  else if (stage === "keyframes") {
    const assets = project.assets || [];
    trackedIds = assets.map((a) => a.id);
    document.getElementById("kbdHint").innerHTML = `<span class="kbd">←</span> <span class="kbd">→</span> 切换母图 · <span class="kbd">G</span> 光学网格 · <span class="kbd">1-4</span> 快捷判定`;

    const monitorHtml = assets.length ? `
      <div class="monitor-shell reveal">
        <div class="monitor-stage">
          <div class="monitor-head">
            <div class="card-id-wrap">
              <span class="card-code" id="kfHeroCode"></span>
              <span class="card-title" id="kfHeroRole" style="color:#edf1f5;"></span>
            </div>
            <div class="ctrl-row">
              <button class="btn btn-ghost" id="guideToggle" type="button">光学网格 / 2.39:1</button>
              <button class="btn btn-ghost" id="kfZoomBtn" type="button">全屏灯箱</button>
            </div>
          </div>
          <div class="viewport-frame">
            <img id="kfHeroImg" alt="">
            <div class="optical-guide" id="opticalGuide">
              <div class="g-thirds"></div><div class="g-scope"></div><div class="g-cross"></div>
            </div>
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
            <span class="mono" style="font-size:11px;color:#8b98a8;" id="kfHeroMeta"></span>
            <div style="min-width:300px;flex:1;max-width:440px;" id="kfHeroDock"></div>
          </div>
        </div>
        <div class="monitor-side">
          <div class="cell-label"><span>ASSET REEL // 母图队列</span><code>${assets.length} PLATES</code></div>
          <div style="display:grid;gap:6px;" id="kfRail">${assets.map((a, i) => `
            <div class="rail-item" data-kf-idx="${i}">
              ${a.src ? `<img class="rail-thumb" src="${esc(a.src)}" alt="">` : `<div class="rail-thumb"></div>`}
              <div class="rail-info">
                <div class="rail-id">${esc(a.id)}</div>
                <div class="rail-sub">${esc(a.role || "")}</div>
              </div>
              <span class="mono" style="font-size:10px;color:var(--muted);" data-rail-st="${esc(a.id)}"></span>
            </div>`).join("")}
          </div>
        </div>
      </div>` : "";

    const gridHtml = `<div class="module-grid cols-2">${assets.map((a, idx) => {
      const st = getItem(a.id);
      return `<article class="shot-card corners reveal" style="animation-delay:${Math.min(idx * 40, 360)}ms" data-card="${esc(a.id)}" data-decision="${esc(st.decision)}">
        <div class="card-head">
          <div class="card-id-wrap">
            <span class="card-code">${esc(a.id)}</span>
            <span class="card-title">${esc(a.role || "")}</span>
          </div>
          <span class="card-tc">${esc(a.model || "NANO BANANA 3")} · ${esc(a.aspect || "16:9")}</span>
        </div>
        <div class="card-body">
          <div class="media-wrap">${a.src ? `<img src="${esc(a.src)}" alt="${esc(a.id)}" data-zoom="${esc(a.id)} · ${esc(a.role || "")}">` : `<span class="mono" style="color:var(--muted);">PENDING</span>`}</div>
          ${a.refs?.length ? `<div class="chip-row">${a.refs.map((r) => `<span class="chip">DERIVED FROM: ${esc(r)}</span>`).join("")}</div>` : ""}
          ${a.prompt ? `<details class="prompt-disc"><summary>PROMPT // 查看英文生图提示词</summary><pre class="prompt-pre">${esc(a.prompt)}</pre></details>` : ""}
          <input class="note-box" data-note="${esc(a.id)}" placeholder="填写重绘意见（如：骨相、服饰颜色、字形、光影调整）..." value="${esc(st.note)}">
          ${makeDock(a.id)}
        </div>
      </article>`;
    }).join("")}</div>`;

    ws.innerHTML = monitorHtml + gridHtml;

    if (assets.length) {
      let activeKf = 0;
      const selectKf = (i) => {
        activeKf = (i + assets.length) % assets.length;
        const a = assets[activeKf];
        document.getElementById("kfHeroCode").textContent = a.id;
        document.getElementById("kfHeroRole").textContent = a.role || "";
        const img = document.getElementById("kfHeroImg");
        img.src = a.src || "";
        img.dataset.zoom = `${a.id} · ${a.role || ""}`;
        document.getElementById("kfHeroMeta").textContent = `${a.model || "Nano Banana 3"} · ${a.aspect || "16:9"} · ${a.refs?.length ? "REFS: " + a.refs.join(", ") : "BASE ANCHOR"}`;
        document.getElementById("kfHeroDock").innerHTML = makeDock(a.id);
        document.querySelectorAll(".rail-item").forEach((el, k) => el.classList.toggle("active", k === activeKf));
      };
      selectKf(0);
      document.querySelectorAll(".rail-item").forEach((el) => el.addEventListener("click", () => selectKf(Number(el.dataset.kfIdx))));
      document.getElementById("guideToggle").addEventListener("click", () => document.getElementById("opticalGuide").classList.toggle("on"));
      document.getElementById("kfZoomBtn").addEventListener("click", () => {
        const img = document.getElementById("kfHeroImg");
        if (img.src) openLightbox(img.src, img.dataset.zoom);
      });
      document.addEventListener("keydown", (e) => {
        if (e.target.matches("input,textarea")) return;
        if (e.key === "ArrowRight") selectKf(activeKf + 1);
        else if (e.key === "ArrowLeft") selectKf(activeKf - 1);
        else if (e.key.toLowerCase() === "g") document.getElementById("opticalGuide").classList.toggle("on");
        else if (["1", "2", "3", "4"].includes(e.key)) {
          const dec = meta.decisions[Number(e.key) - 1];
          if (dec) { applyDecision(assets[activeKf].id, dec[0]); selectKf(activeKf); }
        }
      });
    }
  }

  // =========================================================================
  // STAGE 03: CLIPS (Theatrical Filmstrip Screening Deck + Ref Lookback)
  // =========================================================================
  else if (stage === "clips") {
    const shots = project.shots || [];
    trackedIds = shots.map((s) => s.id);
    const playable = shots.filter((s) => s.hd_src || s.clip_src);
    document.getElementById("kbdHint").innerHTML = `<span class="kbd">Space</span> 播停 · <span class="kbd">←</span> <span class="kbd">→</span> 切镜 · <span class="kbd">G</span> 辅助线 · <span class="kbd">1-4</span> 快捷判定`;

    const totalDur = playable.reduce((acc, s) => acc + (Number(s.duration) || 6), 0) || 1;
    const deckHtml = playable.length ? `
      <div class="monitor-shell reveal">
        <div class="monitor-stage">
          <div class="monitor-head">
            <div class="card-id-wrap">
              <span class="card-code" id="seqCode"></span>
              <span class="card-title" id="seqTitle" style="color:#edf1f5;"></span>
            </div>
            <div class="ctrl-row">
              <span class="mono" style="font-size:12px;color:var(--cyan);" id="seqTC">00:00:00:00</span>
              <button class="btn btn-ghost" id="seqGuideBtn" type="button">2.39:1 辅助线</button>
              <button class="btn btn-signal" id="seqPlayAll" type="button">从第 1 镜连播</button>
            </div>
          </div>
          <div class="viewport-frame">
            <video id="seqPlayer" controls playsinline></video>
            <div class="optical-guide" id="seqGuide"><div class="g-thirds"></div><div class="g-scope"></div><div class="g-cross"></div></div>
          </div>
          <div class="filmstrip" id="filmstrip">${playable.map((s, i) => {
            const pct = ((Number(s.duration) || 6) / totalDur * 100).toFixed(2);
            return `<button class="fs-cell" data-fs-idx="${i}" data-fs-id="${esc(s.id)}" style="flex:0 0 ${pct}%;" title="${esc(s.id)} · ${esc(s.scene || "")}">${esc(s.id.replace("SHOT_", ""))}</button>`;
          }).join("")}</div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
            <span style="font-size:12px;color:#94a3b8;flex:1;" id="seqBeat"></span>
            <div style="min-width:290px;" id="seqDock"></div>
          </div>
        </div>
        <div class="monitor-side">
          <div class="cell-label"><span>DAILIES REEL // 样片序列</span><code>${playable.length} CLIPS</code></div>
          <div style="display:grid;gap:6px;" id="seqRail">${playable.map((s, i) => `
            <div class="rail-item" data-seq-idx="${i}">
              ${s.ref_previews?.[0]?.src ? `<img class="rail-thumb" src="${esc(s.ref_previews[0].src)}" alt="">` : `<div class="rail-thumb"></div>`}
              <div class="rail-info">
                <div class="rail-id">${esc(s.id)} · ${esc(s.duration || "")}S</div>
                <div class="rail-sub">${esc(s.scene || "")}</div>
              </div>
              <span class="mono" style="font-size:10px;color:var(--muted);" data-rail-st="${esc(s.id)}"></span>
            </div>`).join("")}
          </div>
        </div>
      </div>` : "";

    const cardsHtml = `<div class="module-grid cols-2">${shots.map((s, idx) => {
      const st = getItem(s.id);
      const ed = getEdit(s.id);
      const vsrc = s.hd_src || s.clip_src;
      return `<article class="shot-card corners reveal" style="animation-delay:${Math.min(idx * 35, 360)}ms" data-card="${esc(s.id)}" data-decision="${esc(st.decision)}">
        <div class="card-head">
          <div class="card-id-wrap">
            <span class="card-code">${esc(s.id)}</span>
            <span class="card-title">${esc(s.scene || "")}</span>
          </div>
          <span class="card-tc">${esc(s.timecode || "")} · ${esc(s.duration || "")}S · ${esc(String(s.mode || "R2V").toUpperCase())}</span>
        </div>
        <div class="card-body">
          <div class="media-wrap">${vsrc ? `<video src="${esc(vsrc)}" controls preload="metadata" playsinline></video>` : `<span class="mono" style="color:var(--muted);">PENDING VIDEO</span>`}</div>
          <div style="font-size:12.5px;color:var(--text-2);">${esc(s.action || "")}</div>
          ${s.ref_previews?.length ? `<div class="ref-strip">
            <span class="mono" style="font-size:10px;color:var(--muted);">母图对照:</span>
            ${s.ref_previews.map((rp) => `<span class="ref-thumb" data-zoom-src="${esc(rp.src)}" data-zoom-cap="${esc(s.id)} 参考母图 · ${esc(rp.id)}"><img src="${esc(rp.src)}" alt="">${esc(rp.id)}</span>`).join("")}
          </div>` : ""}
          <div class="field-row">
            <div class="field"><label>入点 TRIM_START (S)</label><input class="mono" data-edit="${esc(s.id)}" data-field="trim_start" value="${esc(ed.trim_start ?? s.trim_start ?? 0.05)}"></div>
            <div class="field"><label>出点 TRIM_END (S)</label><input class="mono" data-edit="${esc(s.id)}" data-field="trim_end" value="${esc(ed.trim_end ?? s.trim_end ?? s.duration ?? "")}"></div>
            <div class="field"><label>后置溶叠 XFADE (S)</label><input class="mono" data-edit="${esc(s.id)}" data-field="xfade_after" value="${esc(ed.xfade_after ?? s.xfade_after ?? 0.25)}"></div>
          </div>
          <input class="note-box" data-note="${esc(s.id)}" placeholder="填写重抽 / 裁切 / 拟音调整意见..." value="${esc(st.note)}">
          ${makeDock(s.id)}
        </div>
      </article>`;
    }).join("")}</div>`;

    ws.innerHTML = deckHtml + cardsHtml;

    window.updateFilmstripColors = () => {
      document.querySelectorAll(".fs-cell").forEach((el) => {
        el.dataset.st = getItem(el.dataset.fsId).decision || "";
      });
    };
    window.updateFilmstripColors();

    if (playable.length) {
      const player = document.getElementById("seqPlayer");
      let activeSeq = 0;
      const loadSeq = (i, autoplay) => {
        activeSeq = (i + playable.length) % playable.length;
        const s = playable[activeSeq];
        player.src = s.hd_src || s.clip_src;
        document.getElementById("seqCode").textContent = s.id;
        document.getElementById("seqTitle").textContent = `· ${s.scene || ""}`;
        document.getElementById("seqBeat").textContent = s.action || "";
        document.getElementById("seqDock").innerHTML = makeDock(s.id);
        document.querySelectorAll(".fs-cell").forEach((el, k) => el.classList.toggle("active", k === activeSeq));
        document.querySelectorAll(".rail-item").forEach((el, k) => el.classList.toggle("active", k === activeSeq));
        if (autoplay) player.play().catch(() => {});
      };
      loadSeq(0, false);
      player.addEventListener("timeupdate", () => {
        document.getElementById("seqTC").textContent = fmtTC(player.currentTime);
      });
      player.addEventListener("ended", () => {
        if (activeSeq + 1 < playable.length) loadSeq(activeSeq + 1, true);
      });
      document.getElementById("seqPlayAll").addEventListener("click", () => loadSeq(0, true));
      document.getElementById("seqGuideBtn").addEventListener("click", () => document.getElementById("seqGuide").classList.toggle("on"));
      document.querySelectorAll(".fs-cell").forEach((el) => el.addEventListener("click", () => loadSeq(Number(el.dataset.fsIdx), true)));
      document.querySelectorAll(".rail-item").forEach((el) => el.addEventListener("click", () => loadSeq(Number(el.dataset.seqIdx), true)));
      document.addEventListener("keydown", (e) => {
        if (e.target.matches("input,textarea")) return;
        if (e.key === " ") { e.preventDefault(); player.paused ? player.play().catch(() => {}) : player.pause(); }
        else if (e.key === "ArrowRight") loadSeq(activeSeq + 1, true);
        else if (e.key === "ArrowLeft") loadSeq(activeSeq - 1, true);
        else if (e.key.toLowerCase() === "g") document.getElementById("seqGuide").classList.toggle("on");
        else if (["1", "2", "3", "4"].includes(e.key)) {
          const dec = meta.decisions[Number(e.key) - 1];
          if (dec) { applyDecision(playable[activeSeq].id, dec[0]); loadSeq(activeSeq, false); }
        }
      });
    }
  }

  // =========================================================================
  // STAGE 04 & 05: ROUGH CUT / MASTER DI CONSOLE & FINAL DELIVERY
  // =========================================================================
  else {
    const bundle = stage === "delivery" ? (project.delivery || project.cut || {}) : (project.cut || {});
    const stems = (project.cut && project.cut.stems) || [];
    trackedIds = [];
    if (bundle.video_src) trackedIds.push("MASTER_VIDEO");
    if (stems.length && stage === "cut") trackedIds.push("AUDIO_STEMS");
    if (bundle.cover_src) trackedIds.push("COVER_3X4");
    if (bundle.qa_sheet_src) trackedIds.push("QA_SHEET");
    document.getElementById("kbdHint").innerHTML = `<span class="kbd">G</span> 切换 2.39:1 监看辅助线 · 点击分轨自动互斥单听`;

    const masterHero = bundle.video_src ? `
      <div class="monitor-shell reveal">
        <div class="monitor-stage">
          <div class="monitor-head">
            <div class="card-id-wrap">
              <span class="card-code">MASTER // 1080P24</span>
              <span class="card-title" style="color:#edf1f5;">${esc(project.title || "")} · 完整成片监看</span>
            </div>
            <div class="ctrl-row">
              <span class="mono" style="font-size:12px;color:var(--cyan);" id="masterTC">00:00:00:00</span>
              <button class="btn btn-ghost" id="masterGuideBtn" type="button">光学网格 / 2.39:1</button>
            </div>
          </div>
          <div class="viewport-frame">
            <video id="masterVideo" src="${esc(bundle.video_src)}" controls playsinline></video>
            <div class="optical-guide" id="masterGuide"><div class="g-thirds"></div><div class="g-scope"></div><div class="g-cross"></div></div>
          </div>
          ${bundle.specs ? `<div class="chip-row">${Object.entries(bundle.specs).map(([k, v]) => `<span class="chip">${esc(k)}: ${esc(v)}</span>`).join("")}</div>` : ""}
          <input class="note-box" data-note="MASTER_VIDEO" placeholder="填写成片节奏、转场、字幕或调色修改意见..." value="${esc(getItem("MASTER_VIDEO").note)}">
          <div data-card="MASTER_VIDEO" data-decision="${esc(getItem("MASTER_VIDEO").decision)}">${makeDock("MASTER_VIDEO")}</div>
        </div>
        <div class="monitor-side">
          <div class="cell-label"><span>${stage === "cut" ? "AUDIO STEMS // 互斥单轨试听" : "DELIVERY LEDGER // 归档清单"}</span><code>48KHZ WAV</code></div>
          ${stems.length ? `<div class="stem-rack">${stems.map((s) => `
            <div class="stem-card" data-stem-card="${esc(s.id)}">
              <div class="stem-top">
                <strong style="font-size:12.5px;">${esc(s.label || s.id)}</strong>
                <span class="eq-bars"><i></i><i></i><i></i><i></i></span>
              </div>
              <audio src="${esc(s.src)}" controls preload="metadata" data-stem-audio="${esc(s.id)}"></audio>
            </div>`).join("")}
          </div>` : ""}
          ${stage === "cut" && stems.length ? `
            <div style="margin-top:8px;" data-card="AUDIO_STEMS" data-decision="${esc(getItem("AUDIO_STEMS").decision)}">
              <input class="note-box" style="margin-bottom:8px;" data-note="AUDIO_STEMS" placeholder="配乐音量、闪避或环境拟音调整意见..." value="${esc(getItem("AUDIO_STEMS").note)}">
              ${makeDock("AUDIO_STEMS")}
            </div>` : ""}
          ${stage === "delivery" && bundle.ledger ? `<div class="lut-row" style="margin-top:10px;">${Object.entries(bundle.ledger).map(([k, v]) => `
            <div class="lut-bar"><span>${esc(k)}</span><span class="mono" style="color:var(--cyan);">${esc(v)}</span></div>`).join("")}</div>` : ""}
        </div>
      </div>` : "";

    const packCards = [];
    if (bundle.cover_src) {
      packCards.push(`<article class="shot-card corners reveal" data-card="COVER_3X4" data-decision="${esc(getItem("COVER_3X4").decision)}">
        <div class="card-head"><div class="card-id-wrap"><span class="card-code">COVER // 3:4</span><span class="card-title">竖版海报封面</span></div><span class="card-tc">1080×1440</span></div>
        <div class="card-body">
          <div class="media-wrap portrait"><img src="${esc(bundle.cover_src)}" alt="3:4 Cover" data-zoom="3:4 海报封面"></div>
          <input class="note-box" data-note="COVER_3X4" placeholder="封面截帧、字体颜色或排版意见..." value="${esc(getItem("COVER_3X4").note)}">
          ${makeDock("COVER_3X4")}
        </div>
      </article>`);
    }
    if (bundle.qa_sheet_src) {
      packCards.push(`<article class="shot-card corners reveal" data-card="QA_SHEET" data-decision="${esc(getItem("QA_SHEET").decision)}">
        <div class="card-head"><div class="card-id-wrap"><span class="card-code">QA SHEET // 4×4</span><span class="card-title">全片抽帧联系表</span></div><span class="card-tc">CLICK TO ZOOM</span></div>
        <div class="card-body">
          <div class="media-wrap"><img src="${esc(bundle.qa_sheet_src)}" alt="QA Sheet" data-zoom="全片 16 格 QA 联系表"></div>
          <input class="note-box" data-note="QA_SHEET" placeholder="连贯性、色温统一或尾卡核验意见..." value="${esc(getItem("QA_SHEET").note)}">
          ${makeDock("QA_SHEET")}
        </div>
      </article>`);
    }
    ws.innerHTML = masterHero + (packCards.length ? `<div class="module-grid cols-2">${packCards.join("")}</div>` : "");

    const mv = document.getElementById("masterVideo");
    if (mv) {
      mv.addEventListener("timeupdate", () => {
        document.getElementById("masterTC").textContent = fmtTC(mv.currentTime);
      });
      document.getElementById("masterGuideBtn").addEventListener("click", () => {
        document.getElementById("masterGuide").classList.toggle("on");
      });
      document.addEventListener("keydown", (e) => {
        if (e.target.matches("input,textarea")) return;
        if (e.key.toLowerCase() === "g") document.getElementById("masterGuide").classList.toggle("on");
      });
    }
    // Solo-audition stems (playing one pauses other stems + master video)
    const stemAudios = [...document.querySelectorAll("audio[data-stem-audio]")];
    stemAudios.forEach((au) => {
      au.addEventListener("play", () => {
        if (mv && !mv.paused) mv.pause();
        stemAudios.forEach((other) => { if (other !== au && !other.paused) other.pause(); });
        document.querySelectorAll(".stem-card").forEach((c) => c.classList.toggle("playing", c.dataset.stemCard === au.dataset.stemAudio));
      });
      au.addEventListener("pause", () => {
        const card = document.querySelector(`.stem-card[data-stem-card="${CSS.escape(au.dataset.stemAudio)}"]`);
        if (card) card.classList.remove("playing");
      });
    });
  }

  // Shared Telemetry & State Sync
  const refreshTelemetry = () => {
    const done = trackedIds.filter((id) => state.items[id]?.decision).length;
    document.getElementById("teleProgress").innerHTML = `REVIEWED: <b>${done}/${trackedIds.length}</b>`;
    document.querySelectorAll("[data-rail-st]").forEach((el) => {
      const dec = getItem(el.dataset.railSt).decision;
      el.textContent = dec ? dec.toUpperCase() : "—";
    });
  };
  const applyDecision = (id, val) => {
    getItem(id).decision = val;
    document.querySelectorAll(`[data-card="${CSS.escape(id)}"]`).forEach((c) => {
      c.dataset.decision = val;
      c.querySelectorAll(`.dec-btn[data-id="${CSS.escape(id)}"]`).forEach((b) => b.classList.toggle("active", b.dataset.val === val));
    });
    document.querySelectorAll(`.dec-btn[data-id="${CSS.escape(id)}"]`).forEach((b) => b.classList.toggle("active", b.dataset.val === val));
    save();
  };

  // Lightbox
  const openLightbox = (src, cap) => {
    document.getElementById("lbImg").src = src;
    document.getElementById("lbCap").textContent = cap || "";
    document.getElementById("lightbox").classList.add("open");
  };
  const closeLightbox = () => document.getElementById("lightbox").classList.remove("open");
  document.getElementById("lbClose").addEventListener("click", closeLightbox);
  document.getElementById("lightbox").addEventListener("click", (e) => {
    if (e.target.id === "lightbox") closeLightbox();
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeLightbox(); });

  // Global Event Delegation
  document.addEventListener("click", (e) => {
    const dec = e.target.closest(".dec-btn");
    if (dec) { applyDecision(dec.dataset.id, dec.dataset.val); return; }
    const zImg = e.target.closest("img[data-zoom]");
    if (zImg) { openLightbox(zImg.src, zImg.dataset.zoom); return; }
    const refThumb = e.target.closest(".ref-thumb[data-zoom-src]");
    if (refThumb) { openLightbox(refThumb.dataset.zoomSrc, refThumb.dataset.zoomCap); }
  });

  document.addEventListener("input", (e) => {
    if (e.target.dataset.note) {
      getItem(e.target.dataset.note).note = e.target.value;
      save();
    } else if (e.target.dataset.edit) {
      const id = e.target.dataset.edit;
      getEdit(id)[e.target.dataset.field] = e.target.value;
      if (!getItem(id).decision) applyDecision(id, meta.decisions[1]?.[0] || meta.decisions[0][0]);
      else save();
    }
  });

  const gn = document.getElementById("globalNote");
  gn.value = state.globalNote;
  gn.addEventListener("input", () => { state.globalNote = gn.value; save(); });

  document.getElementById("approveAllBtn").addEventListener("click", () => {
    const okVal = meta.decisions[0][0];
    trackedIds.forEach((id) => { if (!getItem(id).decision) applyDecision(id, okVal); });
  });

  document.getElementById("themeBtn").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("movie-maker-v2:theme", next);
  });

  // Clipboard & Structured Markdown Export
  const showToast = (msg) => {
    const t = document.getElementById("toast");
    t.textContent = msg;
    t.classList.add("show");
    setTimeout(() => t.classList.remove("show"), 2600);
  };
  const copyText = async (text, msg) => {
    try { await navigator.clipboard.writeText(text); }
    catch {
      const ta = document.createElement("textarea");
      ta.value = text; document.body.appendChild(ta); ta.select();
      document.execCommand("copy"); ta.remove();
    }
    showToast(msg);
  };

  const buildStageMarkdown = (stKey, stState, stIds, stDecisions, stNum) => {
    const okVal = stDecisions[0][0];
    const labelFor = (val) => (stDecisions.find((d) => d[0] === val)?.[1]) || "未标记";
    const lines = [`# Re: ${project.title || "Movie Maker"} · Stage ${stNum} (${stKey})`, ""];
    const approved = [], changes = [];
    stIds.forEach((id) => {
      const st = stState.items[id] || { decision: "", note: "" };
      const ed = stState.edits[id] || {};
      const hasEdits = Object.keys(ed).length > 0;
      if ((st.decision === okVal || !st.decision) && !st.note && !hasEdits) approved.push(id);
      else {
        const parts = [`- **${id}** [${labelFor(st.decision)}]`];
        if (st.note) parts.push(`  - 说明：${st.note}`);
        Object.entries(ed).forEach(([k, v]) => parts.push(`  - \`${k}\`: ${v}`));
        changes.push(parts.join("\n"));
      }
    });
    if (approved.length) { lines.push(`## 已通过（${approved.length} 项）`, approved.join(", "), ""); }
    if (changes.length) { lines.push(`## 需修改 / 处理（${changes.length} 项）`, ...changes, ""); }
    if (stState.globalNote?.trim()) { lines.push("## 整体意见", stState.globalNote.trim(), ""); }
    return lines.join("\n");
  };

  document.getElementById("copyBtn").addEventListener("click", () => {
    const md = buildStageMarkdown(stage, state, trackedIds, meta.decisions, meta.num);
    copyText(md, "已复制本关结构化 Markdown 审阅反馈，可直接贴回对话");
  });

  document.getElementById("copyAllBtn").addEventListener("click", () => {
    const blocks = [`# 全流程跨关审阅汇总 · ${project.title || "Movie Maker"}`, ""];
    stages.forEach((st) => {
      const sData = st.key === stage ? state : loadState(st.key);
      const ids = Object.keys(sData.items);
      if (!ids.length && !sData.globalNote) return;
      blocks.push(`## Stage ${st.num} · ${st.label} (${st.key})`);
      ids.forEach((id) => {
        const it = sData.items[id];
        const ed = sData.edits[id] || {};
        if (it.decision || it.note || Object.keys(ed).length) {
          blocks.push(`- **${id}** [${it.decision || "note"}]${it.note ? " — " + it.note : ""}`);
          Object.entries(ed).forEach(([k, v]) => blocks.push(`  - \`${k}\`: ${v}`));
        }
      });
      if (sData.globalNote?.trim()) blocks.push(`> 整片意见：${sData.globalNote.trim()}`);
      blocks.push("");
    });
    copyText(blocks.join("\n"), "已复制全流程跨关审阅汇总");
  });

  refreshTelemetry();
  renderConduit();
})();
</script>
</body>
</html>
"""


def detect_available_stages(out_dir: Path, force_stages: list[str] | None = None) -> list[str]:
    found = set(force_stages or [])
    if out_dir.exists():
        for st, fname in STAGE_FILES.items():
            if (out_dir / fname).exists():
                found.add(st)
    return [st for st in STAGES if st in found]


def render_review_html(
    project_path: Path,
    stage: str,
    output_path: Path,
    inline_images: bool = False,
    available_stages: list[str] | None = None,
) -> Path:
    project = json.loads(project_path.read_text(encoding="utf-8"))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    avail = detect_available_stages(output_path.parent, [*(available_stages or []), stage])
    payload = prepare_payload(project, stage, project_path.parent, output_path.parent, inline_images, avail)
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    title = f"{project.get('title', 'Movie Maker')} · STAGE {STAGE_META[stage]['num']} {STAGE_META[stage]['title']}"
    doc = HTML_TEMPLATE.replace("__PAGE_TITLE__", html.escape(title)).replace("__JSON_DATA__", safe_json)
    output_path.write_text(doc, encoding="utf-8")
    return output_path


def render_all_stages(project_path: Path, out_dir: Path, inline_images: bool = False) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    all_list = list(STAGES)
    outputs = []
    for st in STAGES:
        outputs.append(render_review_html(project_path, st, out_dir / STAGE_FILES[st], inline_images, all_list))
    return outputs


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Next-Gen WE3-GRID Cinema Screening Room HTML review workbenches")
    ap.add_argument("stage", choices=[*STAGES, "all"])
    ap.add_argument("project", type=Path, help="Path to project.json")
    ap.add_argument("-o", "--output", type=Path, required=True, help="Output HTML file (or directory for 'all')")
    ap.add_argument("--inline-images", action="store_true", help="Embed local images as base64 data URIs")
    args = ap.parse_args()

    proj = args.project.resolve()
    if args.stage == "all":
        outs = render_all_stages(proj, args.output.resolve(), args.inline_images)
        for o in outs:
            print(f"Built -> {o}")
    else:
        out = render_review_html(proj, args.stage, args.output.resolve(), args.inline_images)
        print(f"Built Stage '{args.stage}' review workbench -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
