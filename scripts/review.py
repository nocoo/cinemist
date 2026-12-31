#!/usr/bin/env python3.11
"""Zero-dependency interactive HTML Review Workbench generator for Movie Maker semi-auto mode.

Generates standalone, matte, Light/Dark cinema review HTML files for all 5 production gates:
  1. storyboard  - Story brief, color anchors, cast/music arc & editable per-shot storyboard
  2. keyframes   - Layer 1 character turnarounds, scene anchors & macro keyframes with lightbox
  3. clips       - Per-shot playable video takes + continuous sequential preview + trim inputs
  4. cut         - Rough-cut/master player + solo audio stem deck + 3:4 cover + QA contact sheet
  5. delivery    - Final 1080p/4K delivery showcase, technical specs & sanitized cost summary

Every gate supports per-item decisions, inline notes persisted in localStorage, and one-click
structured Markdown feedback export to paste straight back into chat.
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

STAGE_META = {
    "storyboard": {
        "num": "01",
        "title": "故事、剧本与分镜审阅台",
        "subtitle": "逐镜核对剧情节奏、景别运镜、光影色系与声音设计 · 直接修改后一键复制反馈",
        "decisions": [
            ("approve", "通过", "ok"),
            ("revise", "需修改", "warn"),
            ("drop", "删除", "bad"),
            ("hold", "待定", "info"),
        ],
    },
    "keyframes": {
        "num": "02",
        "title": "母图与分镜定妆图审阅台",
        "subtitle": "点击任意图片全屏放大 · 检查角色骨相锁脸、场景服化道与关键帧字形后一键复制反馈",
        "decisions": [
            ("approve", "通过", "ok"),
            ("tweak", "微调重绘", "warn"),
            ("reframe", "换构图", "bad"),
            ("hold", "待定", "info"),
        ],
    },
    "clips": {
        "num": "03",
        "title": "分镜动态样片审阅台",
        "subtitle": "支持顶部连续串播全片预览与逐镜播放 · 检查动作、口型、环境音并微调入出点",
        "decisions": [
            ("approve", "通过", "ok"),
            ("trim", "改剪点", "info"),
            ("reshoot", "重抽镜头", "bad"),
            ("audio", "调音效", "warn"),
        ],
    },
    "cut": {
        "num": "04",
        "title": "精剪、配乐与包装总审台",
        "subtitle": "常速通看成片、单听各条无损分轨、核验 3:4 封面与全片 QA 联系表",
        "decisions": [
            ("approve", "锁定母带", "ok"),
            ("recut", "局部重剪", "warn"),
            ("remix", "调配乐混音", "info"),
            ("repack", "换封面/尾卡", "bad"),
        ],
    },
    "delivery": {
        "num": "05",
        "title": "高清母带与归档交付台",
        "subtitle": "最终成片、封面、分轨与技术规格汇总 · 随时可按镜头 ID 增量重剪",
        "decisions": [
            ("accept", "确认归档", "ok"),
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


def prepare_payload(project: dict[str, Any], stage: str, project_dir: Path, out_dir: Path, inline_images: bool) -> dict[str, Any]:
    data = json.loads(json.dumps(project))
    for asset in data.get("assets", []):
        asset["src"] = resolve_media_src(asset.get("file"), project_dir, out_dir, inline_images)
    for shot in data.get("shots", []):
        shot["clip_src"] = resolve_media_src(shot.get("clip"), project_dir, out_dir, False)
        shot["hd_src"] = resolve_media_src(shot.get("hd_clip"), project_dir, out_dir, False)
        shot["keyframe_src"] = resolve_media_src(shot.get("keyframe"), project_dir, out_dir, inline_images)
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
    return {
        "stage": stage,
        "meta": STAGE_META[stage],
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
  --bg: #0d1117;
  --surface: #151b23;
  --surface-2: #1c2430;
  --border: #283242;
  --text: #e8edf2;
  --muted: #8b98a8;
  --accent: #3aa76d;
  --accent-soft: rgba(58,167,109,0.16);
  --warm: #e8a856;
  --warm-soft: rgba(232,168,86,0.16);
  --bad: #e05d5d;
  --bad-soft: rgba(224,93,93,0.16);
  --info: #58a6ff;
  --info-soft: rgba(88,166,255,0.16);
  --radius: 12px;
  --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  --sans: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
}
[data-theme="light"] {
  --bg: #f4f3ee;
  --surface: #ffffff;
  --surface-2: #efede6;
  --border: #dcd8cd;
  --text: #1c2128;
  --muted: #5d6672;
  --accent: #22784b;
  --accent-soft: rgba(34,120,75,0.12);
  --warm: #b5741f;
  --warm-soft: rgba(181,116,31,0.13);
  --bad: #c43c3c;
  --bad-soft: rgba(196,60,60,0.12);
  --info: #1f6feb;
  --info-soft: rgba(31,111,235,0.12);
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: var(--sans);
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}
.topbar {
  position: sticky;
  top: 0;
  z-index: 40;
  background: color-mix(in srgb, var(--bg) 88%, transparent);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border);
  padding: 12px 24px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.brand { display: flex; align-items: center; gap: 12px; }
.stage-pill {
  font-family: var(--mono);
  font-size: 12px;
  font-weight: 700;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  border: 1px solid color-mix(in srgb, var(--accent) 40%, transparent);
}
.top-title { font-size: 16px; font-weight: 700; margin: 0; }
.top-sub { font-size: 12px; color: var(--muted); }
.top-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.stat-chip {
  font-family: var(--mono);
  font-size: 12px;
  padding: 5px 10px;
  border-radius: 8px;
  background: var(--surface);
  border: 1px solid var(--border);
  color: var(--muted);
}
.btn {
  appearance: none;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text);
  font: 600 13px/1 var(--sans);
  padding: 9px 14px;
  border-radius: 8px;
  cursor: pointer;
  transition: border-color .15s, background .15s, transform .08s;
}
.btn:hover { border-color: var(--accent); }
.btn:active { transform: translateY(1px); }
.btn-primary {
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}
.btn-primary:hover { filter: brightness(1.08); }
.container { max-width: 1320px; margin: 0 auto; padding: 24px 24px 96px; }
.brief-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 14px;
  margin-bottom: 24px;
}
.panel {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px 18px;
}
.panel h3 {
  margin: 0 0 8px;
  font-size: 13px;
  text-transform: uppercase;
  letter-spacing: .04em;
  color: var(--muted);
}
.palette { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 8px; }
.swatch {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 10px;
  border-radius: 8px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  font-size: 12px;
}
.swatch-dot {
  width: 14px;
  height: 14px;
  border-radius: 4px;
  border: 1px solid rgba(255,255,255,0.22);
}
.stage-nav {
  display: flex;
  gap: 6px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}
.stage-step {
  font-size: 12px;
  padding: 5px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  color: var(--muted);
  background: var(--surface);
}
.stage-step.active {
  color: var(--accent);
  border-color: var(--accent);
  background: var(--accent-soft);
  font-weight: 700;
}
.cards { display: grid; gap: 16px; }
.cards.grid-2 { grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); }
.cards.grid-3 { grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); }
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
  transition: border-color .18s;
}
.card[data-decision="approve"], .card[data-decision="accept"] { border-color: color-mix(in srgb, var(--accent) 65%, var(--border)); }
.card[data-decision="revise"], .card[data-decision="tweak"], .card[data-decision="audio"], .card[data-decision="recut"], .card[data-decision="followup"] { border-color: color-mix(in srgb, var(--warm) 70%, var(--border)); }
.card[data-decision="drop"], .card[data-decision="reframe"], .card[data-decision="reshoot"], .card[data-decision="repack"] { border-color: color-mix(in srgb, var(--bad) 75%, var(--border)); }
.card[data-decision="hold"], .card[data-decision="trim"], .card[data-decision="remix"] { border-color: color-mix(in srgb, var(--info) 70%, var(--border)); }
.card-head {
  padding: 12px 16px;
  border-bottom: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  background: var(--surface-2);
}
.card-id {
  font-family: var(--mono);
  font-size: 13px;
  font-weight: 700;
  color: var(--warm);
}
.card-meta { font-size: 12px; color: var(--muted); }
.card-body { padding: 14px 16px; display: grid; gap: 10px; }
.media-box {
  position: relative;
  background: #07090c;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid var(--border);
  aspect-ratio: 16 / 9;
  display: flex;
  align-items: center;
  justify-content: center;
}
.media-box.portrait { aspect-ratio: 3 / 4; max-height: 460px; margin: 0 auto; }
.media-box img, .media-box video {
  width: 100%;
  height: 100%;
  object-fit: contain;
  display: block;
}
.media-box img { cursor: zoom-in; }
.field-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 8px;
}
.field label {
  display: block;
  font-size: 11px;
  color: var(--muted);
  margin-bottom: 4px;
}
.field input, .field textarea, .note-input {
  width: 100%;
  background: var(--surface-2);
  color: var(--text);
  border: 1px solid var(--border);
  border-radius: 7px;
  padding: 7px 10px;
  font: 13px/1.45 var(--sans);
  resize: vertical;
}
.field input:focus, .field textarea:focus, .note-input:focus {
  outline: none;
  border-color: var(--accent);
}
.tags { display: flex; flex-wrap: wrap; gap: 6px; }
.tag {
  font-family: var(--mono);
  font-size: 11px;
  padding: 3px 8px;
  border-radius: 6px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: var(--muted);
}
details {
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 8px 12px;
  background: var(--surface-2);
}
summary { cursor: pointer; font-size: 12px; color: var(--muted); font-weight: 600; }
pre.prompt-box {
  margin: 8px 0 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: var(--mono);
  font-size: 11.5px;
  color: var(--text);
}
.dock {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding-top: 6px;
  border-top: 1px solid var(--border);
}
.dec-btn {
  flex: 1;
  min-width: 74px;
  padding: 7px 10px;
  border-radius: 7px;
  border: 1px solid var(--border);
  background: var(--surface-2);
  color: var(--muted);
  font: 600 12px/1 var(--sans);
  cursor: pointer;
}
.dec-btn.active[data-tone="ok"] { background: var(--accent-soft); border-color: var(--accent); color: var(--accent); }
.dec-btn.active[data-tone="warn"] { background: var(--warm-soft); border-color: var(--warm); color: var(--warm); }
.dec-btn.active[data-tone="bad"] { background: var(--bad-soft); border-color: var(--bad); color: var(--bad); }
.dec-btn.active[data-tone="info"] { background: var(--info-soft); border-color: var(--info); color: var(--info); }
.seq-deck {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
  margin-bottom: 20px;
  display: grid;
  grid-template-columns: minmax(320px, 1.4fr) 1fr;
  gap: 16px;
  align-items: start;
}
.seq-list { display: grid; gap: 6px; max-height: 360px; overflow-y: auto; }
.seq-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 7px 10px;
  border-radius: 7px;
  border: 1px solid var(--border);
  background: var(--surface-2);
  cursor: pointer;
  font-size: 12px;
}
.seq-item.playing { border-color: var(--accent); background: var(--accent-soft); color: var(--text); }
.stem-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 10px; }
.stem-row {
  padding: 10px 12px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 8px;
}
.stem-row audio { width: 100%; margin-top: 6px; height: 34px; }
.global-note {
  margin-top: 24px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
}
.toast {
  position: fixed;
  bottom: 24px;
  right: 24px;
  background: var(--accent);
  color: #fff;
  padding: 11px 16px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 600;
  opacity: 0;
  pointer-events: none;
  transform: translateY(10px);
  transition: opacity .2s, transform .2s;
  z-index: 90;
}
.toast.show { opacity: 1; transform: translateY(0); }
.lightbox {
  position: fixed;
  inset: 0;
  background: rgba(5, 8, 12, 0.92);
  display: none;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  padding: 24px;
  z-index: 100;
}
.lightbox.open { display: flex; }
.lightbox img { max-width: 94vw; max-height: 82vh; border-radius: 8px; border: 1px solid #334155; }
.lightbox-cap { margin-top: 12px; color: #e2e8f0; font-size: 14px; text-align: center; }
@media (max-width: 820px) {
  .cards.grid-2, .seq-deck { grid-template-columns: 1fr; }
}
</style>
</head>
<body>
<header class="topbar">
  <div class="brand">
    <span class="stage-pill" id="stagePill"></span>
    <div>
      <h1 class="top-title" id="pageTitle"></h1>
      <div class="top-sub" id="pageSub"></div>
    </div>
  </div>
  <div class="top-actions">
    <span class="stat-chip" id="statChip"></span>
    <button class="btn" id="approveAllBtn" type="button">全部标记通过</button>
    <button class="btn" id="themeBtn" type="button">浅色/深色</button>
    <button class="btn btn-primary" id="copyBtn" type="button">一键复制审阅反馈</button>
  </div>
</header>

<main class="container">
  <div class="stage-nav" id="stageNav"></div>
  <section class="brief-grid" id="briefGrid"></section>
  <section id="mainContent"></section>
  <section class="global-note">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
      <strong style="font-size:14px;">整片补充意见（可选）</strong>
      <span style="font-size:12px;color:var(--muted);">所有修改自动存入本机浏览器，刷新不丢失</span>
    </div>
    <textarea class="note-input" id="globalNote" rows="3" placeholder="写下整体节奏、色系、配乐或下一步指令（例如：除标注镜头外全部通过，进入下一关）"></textarea>
  </section>
</main>

<div class="lightbox" id="lightbox">
  <img id="lbImg" alt="">
  <div class="lightbox-cap" id="lbCap"></div>
</div>
<div class="toast" id="toast">已复制结构化 Markdown 反馈，直接粘贴回对话即可</div>

<script id="mm-data" type="application/json">__JSON_DATA__</script>
<script>
(() => {
  const DATA = JSON.parse(document.getElementById("mm-data").textContent);
  const { stage, meta, project } = DATA;
  const storeKey = `movie-maker:${project.id || project.title || "film"}:${stage}`;
  const state = JSON.parse(localStorage.getItem(storeKey) || "{}");
  state.items = state.items || {};
  state.edits = state.edits || {};
  state.globalNote = state.globalNote || "";

  const save = () => {
    localStorage.setItem(storeKey, JSON.stringify(state));
    updateStats();
  };

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  document.getElementById("stagePill").textContent = `STAGE ${meta.num} · ${stage.toUpperCase()}`;
  document.getElementById("pageTitle").textContent = `${project.title || "Movie Maker"} — ${meta.title}`;
  document.getElementById("pageSub").textContent = meta.subtitle;

  const allStages = [
    ["storyboard", "01 故事与分镜"],
    ["keyframes", "02 母图与关键帧"],
    ["clips", "03 动态样片"],
    ["cut", "04 精剪与配乐"],
    ["delivery", "05 高清交付"],
  ];
  document.getElementById("stageNav").innerHTML = allStages
    .map(([k, lbl]) => `<span class="stage-step ${k === stage ? "active" : ""}">${lbl}</span>`)
    .join("");

  const briefParts = [];
  if (project.intent || project.logline || project.duration_target) {
    briefParts.push(`<div class="panel"><h3>项目简报</h3>
      <div style="font-size:13px;">${esc(project.logline || project.intent || "")}</div>
      <div class="tags" style="margin-top:8px;">
        ${project.duration_target ? `<span class="tag">目标片长 ${esc(project.duration_target)}</span>` : ""}
        ${project.aspect ? `<span class="tag">画幅 ${esc(project.aspect)}</span>` : ""}
        ${project.dialogue_mode ? `<span class="tag">叙事 ${esc(project.dialogue_mode)}</span>` : ""}
        ${project.models?.image ? `<span class="tag">生图 ${esc(project.models.image)}</span>` : ""}
        ${project.models?.video ? `<span class="tag">视频 ${esc(project.models.video)}</span>` : ""}
        ${project.models?.music ? `<span class="tag">配乐 ${esc(project.models.music)}</span>` : ""}
      </div></div>`);
  }
  if (project.palette && project.palette.length) {
    briefParts.push(`<div class="panel"><h3>全局视觉色板</h3><div class="palette">${
      project.palette.map((c) => `<span class="swatch"><span class="swatch-dot" style="background:${esc(c.hex)}"></span><span>${esc(c.name)} <code>${esc(c.hex)}</code></span></span>`).join("")
    }</div>${project.continuity ? `<div style="margin-top:8px;font-size:12px;color:var(--muted);">${esc(project.continuity)}</div>` : ""}</div>`);
  }
  if (project.sound_design) {
    briefParts.push(`<div class="panel"><h3>声音与配乐设计</h3><div style="font-size:13px;">${esc(project.sound_design)}</div></div>`);
  }
  document.getElementById("briefGrid").innerHTML = briefParts.join("");

  const getItemState = (id) => (state.items[id] = state.items[id] || { decision: "", note: "" });
  const getEditState = (id) => (state.edits[id] = state.edits[id] || {});

  const makeDock = (id) => {
    const cur = getItemState(id).decision;
    return `<div class="dock">${meta.decisions.map(([val, lbl, tone]) =>
      `<button class="dec-btn ${cur === val ? "active" : ""}" data-id="${esc(id)}" data-val="${val}" data-tone="${tone}" type="button">${lbl}</button>`
    ).join("")}</div>`;
  };

  let trackedIds = [];
  const main = document.getElementById("mainContent");

  if (stage === "storyboard") {
    const shots = project.shots || [];
    trackedIds = shots.map((s) => s.id);
    main.innerHTML = `<div class="cards">${shots.map((s, idx) => {
      const ed = getEditState(s.id);
      const st = getItemState(s.id);
      return `<article class="card" data-card="${esc(s.id)}" data-decision="${esc(st.decision)}">
        <div class="card-head">
          <div><span class="card-id">${esc(s.id)}</span> · <strong>${esc(s.scene || `第 ${idx + 1} 镜`)}</strong></div>
          <div class="card-meta">${esc(s.timecode || "")} · ${esc(s.duration || "")}s · ${esc(s.mode || "r2v")}</div>
        </div>
        <div class="card-body">
          <div class="field-grid">
            <div class="field"><label>时长 (秒)</label><input data-edit="${esc(s.id)}" data-field="duration" value="${esc(ed.duration ?? s.duration ?? "")}"></div>
            <div class="field"><label>景别</label><input data-edit="${esc(s.id)}" data-field="shot_size" value="${esc(ed.shot_size ?? s.shot_size ?? "")}"></div>
            <div class="field"><label>运镜</label><input data-edit="${esc(s.id)}" data-field="camera" value="${esc(ed.camera ?? s.camera ?? "")}"></div>
          </div>
          <div class="field"><label>画面内容与动作（可直接改写）</label><textarea rows="2" data-edit="${esc(s.id)}" data-field="action">${esc(ed.action ?? s.action ?? "")}</textarea></div>
          <div class="field-grid">
            <div class="field"><label>光影与氛围</label><textarea rows="2" data-edit="${esc(s.id)}" data-field="lighting">${esc(ed.lighting ?? s.lighting ?? "")}</textarea></div>
            <div class="field"><label>声音 / 台词 / 环境拟音</label><textarea rows="2" data-edit="${esc(s.id)}" data-field="audio">${esc(ed.audio ?? s.audio ?? "")}</textarea></div>
          </div>
          ${s.refs?.length ? `<div class="tags">${s.refs.map((r) => `<span class="tag">ref: ${esc(r)}</span>`).join("")}</div>` : ""}
          <input class="note-input" data-note="${esc(s.id)}" placeholder="本镜补充修改说明（可选）..." value="${esc(st.note)}">
          ${makeDock(s.id)}
        </div>
      </article>`;
    }).join("")}</div>`;
  } else if (stage === "keyframes") {
    const assets = project.assets || [];
    trackedIds = assets.map((a) => a.id);
    main.innerHTML = `<div class="cards grid-2">${assets.map((a) => {
      const st = getItemState(a.id);
      return `<article class="card" data-card="${esc(a.id)}" data-decision="${esc(st.decision)}">
        <div class="card-head">
          <div><span class="card-id">${esc(a.id)}</span> · <strong>${esc(a.role || a.title || "")}</strong></div>
          <div class="card-meta">${esc(a.model || "Nano Banana 3")} ${a.aspect ? "· " + esc(a.aspect) : ""}</div>
        </div>
        <div class="card-body">
          <div class="media-box">${a.src ? `<img src="${esc(a.src)}" alt="${esc(a.id)}" data-zoom="${esc(a.id)} · ${esc(a.role || "")}">` : `<span class="card-meta">待生成图片</span>`}</div>
          ${a.refs?.length ? `<div class="tags">${a.refs.map((r) => `<span class="tag">基于: ${esc(r)}</span>`).join("")}</div>` : ""}
          ${a.prompt ? `<details><summary>查看生成提示词</summary><pre class="prompt-box">${esc(a.prompt)}</pre></details>` : ""}
          <input class="note-input" data-note="${esc(a.id)}" placeholder="填写重绘意见（如：换衣领颜色、人物更年轻、调整视角）..." value="${esc(st.note)}">
          ${makeDock(a.id)}
        </div>
      </article>`;
    }).join("")}</div>`;
  } else if (stage === "clips") {
    const shots = project.shots || [];
    trackedIds = shots.map((s) => s.id);
    const playable = shots.filter((s) => s.hd_src || s.clip_src);
    const seqHtml = playable.length ? `<div class="seq-deck">
      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <strong style="font-size:14px;">全片连续串播预览（Play All）</strong>
          <div style="display:flex;gap:8px;">
            <button class="btn" id="seqPlayBtn" type="button">从第 1 镜连播</button>
            <span class="stat-chip" id="seqNow">就绪</span>
          </div>
        </div>
        <div class="media-box"><video id="seqPlayer" controls playsinline></video></div>
      </div>
      <div class="seq-list" id="seqList">${playable.map((s, i) =>
        `<div class="seq-item" data-seq-idx="${i}"><span><strong>${esc(s.id)}</strong> · ${esc(s.scene || "")}</span><span class="card-meta">${esc(s.duration || "")}s</span></div>`
      ).join("")}</div>
    </div>` : "";

    main.innerHTML = seqHtml + `<div class="cards grid-2">${shots.map((s) => {
      const st = getItemState(s.id);
      const ed = getEditState(s.id);
      const vsrc = s.hd_src || s.clip_src;
      return `<article class="card" data-card="${esc(s.id)}" data-decision="${esc(st.decision)}">
        <div class="card-head">
          <div><span class="card-id">${esc(s.id)}</span> · <strong>${esc(s.scene || "")}</strong></div>
          <div class="card-meta">${esc(s.duration || "")}s · ${esc(s.mode || "r2v")}</div>
        </div>
        <div class="card-body">
          <div class="media-box">${vsrc ? `<video src="${esc(vsrc)}" controls preload="metadata" playsinline></video>` : `<span class="card-meta">待生成视频</span>`}</div>
          <div style="font-size:12.5px;color:var(--muted);">${esc(s.action || "")}</div>
          <div class="field-grid">
            <div class="field"><label>入点 trim_start (s)</label><input data-edit="${esc(s.id)}" data-field="trim_start" value="${esc(ed.trim_start ?? s.trim_start ?? 0.05)}"></div>
            <div class="field"><label>出点 trim_end (s)</label><input data-edit="${esc(s.id)}" data-field="trim_end" value="${esc(ed.trim_end ?? s.trim_end ?? s.duration ?? "")}"></div>
            <div class="field"><label>后置溶叠 xfade (s)</label><input data-edit="${esc(s.id)}" data-field="xfade_after" value="${esc(ed.xfade_after ?? s.xfade_after ?? 0.25)}"></div>
          </div>
          <input class="note-input" data-note="${esc(s.id)}" placeholder="填写重抽/裁切/音效意见（如：第 3 秒有穿帮、裁掉前 0.5 秒、保留风声）..." value="${esc(st.note)}">
          ${makeDock(s.id)}
        </div>
      </article>`;
    }).join("")}</div>`;

    if (playable.length) {
      const player = document.getElementById("seqPlayer");
      const now = document.getElementById("seqNow");
      const items = [...document.querySelectorAll(".seq-item")];
      let idx = 0;
      const loadIdx = (i, autoplay) => {
        idx = i;
        const s = playable[i];
        player.src = s.hd_src || s.clip_src;
        now.textContent = `${s.id} (${i + 1}/${playable.length})`;
        items.forEach((el, k) => el.classList.toggle("playing", k === i));
        if (autoplay) player.play().catch(() => {});
      };
      loadIdx(0, false);
      player.addEventListener("ended", () => { if (idx + 1 < playable.length) loadIdx(idx + 1, true); });
      document.getElementById("seqPlayBtn").addEventListener("click", () => loadIdx(0, true));
      items.forEach((el) => el.addEventListener("click", () => loadIdx(Number(el.dataset.seqIdx), true)));
    }
  } else {
    const bundle = stage === "delivery" ? (project.delivery || project.cut || {}) : (project.cut || {});
    const blocks = [
      { id: "MASTER_VIDEO", title: "全片母带成片", type: "video", src: bundle.video_src, specs: bundle.specs },
      { id: "AUDIO_STEMS", title: "独立无损分轨试听", type: "stems", stems: (project.cut && project.cut.stems) || [] },
      { id: "COVER_3X4", title: "封面海报（3:4）", type: "cover", src: bundle.cover_src },
      { id: "QA_SHEET", title: "全片 QA 联系表", type: "qa", src: bundle.qa_sheet_src },
    ].filter((b) => (b.type === "stems" ? b.stems.length > 0 : Boolean(b.src)));
    trackedIds = blocks.map((b) => b.id);

    main.innerHTML = `<div class="cards grid-2">${blocks.map((b) => {
      const st = getItemState(b.id);
      let body = "";
      if (b.type === "video") {
        body = `<div class="media-box"><video src="${esc(b.src)}" controls playsinline></video></div>`;
        if (b.specs) {
          body += `<div class="tags">${Object.entries(b.specs).map(([k, v]) => `<span class="tag">${esc(k)}: ${esc(v)}</span>`).join("")}</div>`;
        }
      } else if (b.type === "stems") {
        body = `<div class="stem-grid">${b.stems.map((s) =>
          `<div class="stem-row"><strong style="font-size:12px;">${esc(s.label || s.id)}</strong><audio src="${esc(s.src)}" controls preload="metadata"></audio></div>`
        ).join("")}</div>`;
      } else {
        body = `<div class="media-box ${b.type === "cover" ? "portrait" : ""}"><img src="${esc(b.src)}" alt="${esc(b.title)}" data-zoom="${esc(b.title)}"></div>`;
      }
      return `<article class="card" data-card="${esc(b.id)}" data-decision="${esc(st.decision)}">
        <div class="card-head"><div><span class="card-id">${esc(b.id)}</span> · <strong>${esc(b.title)}</strong></div></div>
        <div class="card-body">
          ${body}
          <input class="note-input" data-note="${esc(b.id)}" placeholder="填写精修意见（可选）..." value="${esc(st.note)}">
          ${makeDock(b.id)}
        </div>
      </article>`;
    }).join("")}</div>`;
  }

  const updateStats = () => {
    const done = trackedIds.filter((id) => state.items[id]?.decision).length;
    document.getElementById("statChip").textContent = `已审 ${done} / ${trackedIds.length}`;
  };
  updateStats();

  document.addEventListener("click", (e) => {
    const dec = e.target.closest(".dec-btn");
    if (dec) {
      const { id, val } = dec.dataset;
      getItemState(id).decision = val;
      const card = document.querySelector(`[data-card="${CSS.escape(id)}"]`);
      if (card) {
        card.dataset.decision = val;
        card.querySelectorAll(".dec-btn").forEach((b) => b.classList.toggle("active", b.dataset.val === val));
      }
      save();
      return;
    }
    const zoomImg = e.target.closest("img[data-zoom]");
    if (zoomImg) {
      document.getElementById("lbImg").src = zoomImg.src;
      document.getElementById("lbCap").textContent = zoomImg.dataset.zoom;
      document.getElementById("lightbox").classList.add("open");
    }
  });

  document.getElementById("lightbox").addEventListener("click", (e) => {
    if (e.target.id === "lightbox" || e.target.id === "lbImg") {
      document.getElementById("lightbox").classList.remove("open");
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") document.getElementById("lightbox").classList.remove("open");
  });

  document.addEventListener("input", (e) => {
    if (e.target.dataset.note) {
      getItemState(e.target.dataset.note).note = e.target.value;
      save();
    } else if (e.target.dataset.edit) {
      getEditState(e.target.dataset.edit)[e.target.dataset.field] = e.target.value;
      if (!getItemState(e.target.dataset.edit).decision) {
        const reviseVal = meta.decisions[1]?.[0] || meta.decisions[0][0];
        getItemState(e.target.dataset.edit).decision = reviseVal;
        const card = document.querySelector(`[data-card="${CSS.escape(e.target.dataset.edit)}"]`);
        if (card) {
          card.dataset.decision = reviseVal;
          card.querySelectorAll(".dec-btn").forEach((b) => b.classList.toggle("active", b.dataset.val === reviseVal));
        }
      }
      save();
    }
  });

  const gn = document.getElementById("globalNote");
  gn.value = state.globalNote;
  gn.addEventListener("input", () => { state.globalNote = gn.value; save(); });

  document.getElementById("approveAllBtn").addEventListener("click", () => {
    const okVal = meta.decisions[0][0];
    trackedIds.forEach((id) => {
      if (!getItemState(id).decision) {
        getItemState(id).decision = okVal;
        const card = document.querySelector(`[data-card="${CSS.escape(id)}"]`);
        if (card) {
          card.dataset.decision = okVal;
          card.querySelectorAll(".dec-btn").forEach((b) => b.classList.toggle("active", b.dataset.val === okVal));
        }
      }
    });
    save();
  });

  document.getElementById("themeBtn").addEventListener("click", () => {
    const root = document.documentElement;
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  });

  const labelFor = (val) => (meta.decisions.find((d) => d[0] === val)?.[1]) || "未标记";

  document.getElementById("copyBtn").addEventListener("click", async () => {
    const lines = [
      `# Re: ${project.title || "Movie Maker"} · Stage ${meta.num} (${stage})`,
      "",
    ];
    const approved = [];
    const changes = [];
    const okVal = meta.decisions[0][0];
    trackedIds.forEach((id) => {
      const st = getItemState(id);
      const ed = state.edits[id] || {};
      const hasEdits = Object.keys(ed).length > 0;
      if ((st.decision === okVal || !st.decision) && !st.note && !hasEdits) {
        approved.push(id);
      } else {
        const parts = [`- **${id}** [${labelFor(st.decision)}]`];
        if (st.note) parts.push(`说明：${st.note}`);
        Object.entries(ed).forEach(([k, v]) => parts.push(`  - \`${k}\`: ${v}`));
        changes.push(parts.join("\n"));
      }
    });
    if (approved.length) {
      lines.push(`## 已通过（${approved.length} 项）`);
      lines.push(approved.join(", "));
      lines.push("");
    }
    if (changes.length) {
      lines.push(`## 需修改 / 处理（${changes.length} 项）`);
      lines.push(...changes);
      lines.push("");
    }
    if (state.globalNote.trim()) {
      lines.push("## 整体意见");
      lines.push(state.globalNote.trim());
      lines.push("");
    }
    const text = lines.join("\n");
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    const toast = document.getElementById("toast");
    toast.classList.add("show");
    setTimeout(() => toast.classList.remove("show"), 2600);
  });
})();
</script>
</body>
</html>
"""


def render_review_html(project_path: Path, stage: str, output_path: Path, inline_images: bool = False) -> Path:
    project = json.loads(project_path.read_text(encoding="utf-8"))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = prepare_payload(project, stage, project_path.parent, output_path.parent, inline_images)
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    title = f"{project.get('title', 'Movie Maker')} · Stage {STAGE_META[stage]['num']} {STAGE_META[stage]['title']}"
    doc = HTML_TEMPLATE.replace("__PAGE_TITLE__", html.escape(title)).replace("__JSON_DATA__", safe_json)
    output_path.write_text(doc, encoding="utf-8")
    return output_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Build an interactive HTML review workbench for a Movie Maker stage")
    ap.add_argument("stage", choices=STAGES)
    ap.add_argument("project", type=Path, help="Path to project.json")
    ap.add_argument("-o", "--output", type=Path, required=True, help="Output HTML file path")
    ap.add_argument("--inline-images", action="store_true", help="Embed local images as base64 data URIs")
    args = ap.parse_args()
    out = render_review_html(args.project.resolve(), args.stage, args.output.resolve(), args.inline_images)
    print(f"Built Stage '{args.stage}' review workbench -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
