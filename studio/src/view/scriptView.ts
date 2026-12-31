import { getDecisionOption, getPrimaryApproveValue } from "../model/phases";
import type { FilmProject, ShotItem } from "../model/types";
import type { ScreeningRoomViewModel } from "../viewmodel/screeningRoomVM";
import { esc, ICONS, renderDecisionDock, renderOpticalGuide } from "./html";

function filterShots(
  vm: ScreeningRoomViewModel,
  shots: ShotItem[],
): ShotItem[] {
  const okVal = getPrimaryApproveValue("script");
  if (vm.scriptFilter === "all") return shots;
  return shots.filter((s) => {
    const dec = vm.getDecision(s.id, "script");
    if (vm.scriptFilter === "pending") return !dec;
    if (vm.scriptFilter === "approved") return dec === okVal;
    return Boolean(dec) && dec !== okVal;
  });
}

function shotScriptBadge(vm: ScreeningRoomViewModel, id: string): string {
  const dec = vm.getDecision(id, "script");
  const opt = getDecisionOption("script", dec);
  if (!opt)
    return `<span class="rail-badge mono" data-rail-st="${esc(id)}">待审</span>`;
  return `<span class="rail-badge mono tone-${opt.tone}" data-rail-st="${esc(id)}">${esc(opt.code)}</span>`;
}

function renderDossierMatrix(
  project: FilmProject,
  allShots: ShotItem[],
  keyframeCount: number,
): string {
  const models = Object.entries(project.models ?? {});
  return `<section class="dossier-strip">
    <div class="dossier-cell">
      <div class="cell-head"><span>STORY LOGLINE // 故事梗概</span><code class="mono">${esc(project.dialogue_mode || "CINEMA")}</code></div>
      <p class="dossier-copy">${esc(project.logline || project.intent || "")}</p>
      <div class="spec-pills">
        <span class="spec-pill">总镜数 ${allShots.length}</span>
        <span class="spec-pill accent">分镜关键帧 ${keyframeCount}/${allShots.length}</span>
        <span class="spec-pill">美术定调 ${(project.assets ?? []).length}</span>
        <span class="spec-pill">片长 ${esc(project.duration_target || "—")}</span>
        <span class="spec-pill">画幅 ${esc(project.aspect || "16:9")}</span>
      </div>
    </div>
    <div class="dossier-cell">
      <div class="cell-head"><span>COLOR SCRIPT // 色彩脚本</span><code class="mono">LUT ANCHORS</code></div>
      <div class="lut-list">${(project.palette ?? [])
        .map(
          (c) => `<div class="lut-row">
            <span class="lut-name"><span class="lut-chip" style="background:${esc(c.hex)}"></span>${esc(c.name)}</span>
            <span class="mono muted">${esc(c.hex)}</span>
          </div>`,
        )
        .join("")}</div>
    </div>
    <div class="dossier-cell">
      <div class="cell-head"><span>SOUND ARCHITECTURE // 声音与配乐</span><code class="mono">48KHZ STEMS</code></div>
      <p class="dossier-copy subtle">${esc(project.sound_design || "纯净环境拟音与原创配乐独立分轨制作。")}</p>
    </div>
    <div class="dossier-cell">
      <div class="cell-head"><span>PRODUCTION PIPELINE // 影像与引擎</span><code class="mono">${esc((project.mode || "semi-auto").toUpperCase())}</code></div>
      <p class="dossier-copy subtle clamp-3">${esc(project.continuity || "")}</p>
      ${
        models.length
          ? `<div class="spec-pills">${models
              .map(
                ([k, v]) =>
                  `<span class="spec-pill">${esc(k.toUpperCase())}: ${esc(String(v).replace(/\s*\([^)]*\)/g, ""))}</span>`,
              )
              .join("")}</div>`
          : ""
      }
    </div>
  </section>`;
}

export function renderScriptInspectorInner(
  vm: ScreeningRoomViewModel,
  shot: ShotItem,
): string {
  const dec = vm.getDecision(shot.id, "script");
  return `<div class="inspector-stack" data-card="${esc(shot.id)}" data-decision="${esc(dec)}">
    <div class="cell-head"><span>SCRIPT SLATE // 分镜脚本编辑</span><code class="mono">${esc(shot.timecode || "")} · ${esc(String(shot.mode || "R2V").toUpperCase())}</code></div>
    <div class="inspector-title-block">
      <div class="card-code">${esc(shot.id)}</div>
      <h2 class="inspector-title">${esc(shot.scene || shot.id)}</h2>
    </div>
    <div class="field-row cols-3">
      <div class="field"><label>时长 (SEC)</label><input class="mono" data-edit="${esc(shot.id)}" data-field="duration" value="${esc(vm.getEdit(shot.id, "duration", shot.duration))}" /></div>
      <div class="field"><label>景别 (SHOT SIZE)</label><input data-edit="${esc(shot.id)}" data-field="shot_size" value="${esc(vm.getEdit(shot.id, "shot_size", shot.shot_size))}" /></div>
      <div class="field"><label>运镜 (CAMERA)</label><input data-edit="${esc(shot.id)}" data-field="camera" value="${esc(vm.getEdit(shot.id, "camera", shot.camera))}" /></div>
    </div>
    <div class="field"><label>画面内容与动作（原地可改）</label><textarea rows="3" data-edit="${esc(shot.id)}" data-field="action">${esc(vm.getEdit(shot.id, "action", shot.action))}</textarea></div>
    <div class="field"><label>光影与色彩氛围</label><textarea rows="2" data-edit="${esc(shot.id)}" data-field="lighting">${esc(vm.getEdit(shot.id, "lighting", shot.lighting))}</textarea></div>
    <div class="field"><label>声音与环境拟音</label><textarea rows="2" data-edit="${esc(shot.id)}" data-field="audio">${esc(vm.getEdit(shot.id, "audio", shot.audio))}</textarea></div>
    ${
      shot.ref_previews?.length
        ? `<div class="ref-compare-block">
            <div class="field-kicker mono">LOOKDEV REFS // 关联定妆母图</div>
            <div class="ref-strip">
              ${shot.ref_previews
                .map(
                  (
                    rp,
                  ) => `<button class="ref-thumb" type="button" data-action="lightbox" data-src="${esc(rp.src)}" data-cap="${esc(shot.id)} 关联母图 · ${esc(rp.id)}" data-meta="LOOKDEV ANCHOR">
                    <img src="${esc(rp.thumb_src || rp.src)}" alt="" loading="lazy" decoding="async" /><span>${esc(rp.id)}</span>
                  </button>`,
                )
                .join("")}
            </div>
          </div>`
        : shot.refs?.length
          ? `<div class="spec-pills">${shot.refs.map((r) => `<span class="spec-pill">REF: ${esc(r)}</span>`).join("")}</div>`
          : ""
    }
    <input class="note-box" data-note="${esc(shot.id)}" value="${esc(vm.getNote(shot.id, "script"))}" placeholder="本镜导演修改批注（可选）..." />
    ${renderDecisionDock(vm, shot.id, "script")}
  </div>`;
}

export function renderScriptView(vm: ScreeningRoomViewModel): string {
  const project = vm.envelope?.project;
  if (!project) return "";

  const allShots = project.shots ?? [];
  const keyframeCount = allShots.filter((s) => Boolean(s.keyframe_src)).length;
  const dossierHtml = renderDossierMatrix(project, allShots, keyframeCount);

  const toolbarHtml = `<div class="stage-toolbar">
    <div class="tool-group">
      <span class="cond tool-title">STORYBOARD &amp; KEYFRAMES // 剧作分镜与关键帧 (${keyframeCount}/${allShots.length} 图)</span>
      ${
        vm.scriptLayout !== "console"
          ? `<div class="seg-group" role="tablist" aria-label="分镜筛选">
              ${(
                [
                  ["all", `全部 (${allShots.length})`],
                  ["pending", "待审"],
                  ["approved", "已定稿"],
                  ["flagged", "需修订"],
                ] as const
              )
                .map(
                  ([key, label]) =>
                    `<button class="seg-btn${vm.scriptFilter === key ? " active" : ""}" type="button" data-action="script-filter" data-val="${key}">${label}</button>`,
                )
                .join("")}
            </div>`
          : ""
      }
    </div>
    <div class="tool-group">
      <button class="seg-btn${vm.opticalGuideOn ? " active" : ""}" type="button" data-action="toggle-guide">${ICONS.frameGuide} 2.39:1 辅助线</button>
      <div class="seg-group" role="tablist" aria-label="分镜视图">
        <button class="seg-btn${vm.scriptLayout === "console" ? " active" : ""}" type="button" data-action="script-layout" data-val="console">${ICONS.console} 分镜监看台</button>
        <button class="seg-btn${vm.scriptLayout === "wall" ? " active" : ""}" type="button" data-action="script-layout" data-val="wall">${ICONS.grid} 图文分镜墙</button>
        <button class="seg-btn${vm.scriptLayout === "sheet" ? " active" : ""}" type="button" data-action="script-layout" data-val="sheet">${ICONS.sheet} 分镜表</button>
      </div>
    </div>
  </div>`;

  if (allShots.length === 0) {
    return `<div class="phase-flow reveal">${dossierHtml}${toolbarHtml}<div class="empty-panel">当前项目尚未写入分镜头脚本。</div></div>`;
  }

  // =========================================================================
  // VIEW 1 (DEFAULT): FULL-BLEED 3-PANE DI STORYBOARD CONSOLE
  // =========================================================================
  if (vm.scriptLayout === "console") {
    const active = allShots[vm.selectedScriptIdx] ?? allShots[0];
    const totalSec =
      allShots.reduce((acc, s) => acc + (Number(s.duration) || 6), 0) || 1;
    const swatches = (project.palette ?? [])
      .map(
        (c) =>
          `<span class="tele-swatch" style="background:${esc(c.hex)}" title="${esc(c.name)} ${esc(c.hex)}"></span>`,
      )
      .join("");

    const railHtml = allShots
      .map(
        (
          s,
          idx,
        ) => `<button class="rail-item${idx === vm.selectedScriptIdx ? " active" : ""}" type="button" data-action="select-script" data-idx="${idx}" data-rail-id="${esc(s.id)}">
          ${s.keyframe_thumb_src || s.keyframe_src ? `<img class="rail-thumb" src="${esc(s.keyframe_thumb_src || s.keyframe_src)}" alt="" loading="lazy" decoding="async" />` : `<div class="rail-thumb empty"></div>`}
          <div class="rail-info">
            <div class="rail-id">${esc(s.id)} · ${esc(s.duration || "")}S</div>
            <div class="rail-sub">${esc(s.scene || "")}</div>
          </div>
          ${shotScriptBadge(vm, s.id)}
        </button>`,
      )
      .join("");

    const filmstripHtml = allShots
      .map((s, idx) => {
        const weight = Math.max(1, Number(s.duration) || 6);
        const dec = vm.getDecision(s.id, "script");
        const opt = getDecisionOption("script", dec);
        return `<button class="fs-cell${idx === vm.selectedScriptIdx ? " active" : ""}" type="button" data-action="select-script" data-idx="${idx}" data-fs-id="${esc(s.id)}" data-tone="${opt?.tone ?? ""}" style="flex:${weight} 1 0;min-width:0;" title="${esc(s.id)} · ${esc(s.scene || "")} (${esc(s.duration || "")}s)">
          <span>${esc(s.id.replace(/^SHOT_/, ""))}</span>
        </button>`;
      })
      .join("");

    const foldBar = `<details class="dossier-fold">
      <summary>
        <span class="fold-left"><strong class="cond cyan">PROJECT DOSSIER</strong><span class="fold-logline">${esc(project.logline || "")}</span></span>
        <span class="fold-right mono">${swatches}<span>${allShots.length} SHOTS · ${keyframeCount}/${allShots.length} KF</span><span class="muted">展开完整制片档案 ▾</span></span>
      </summary>
      ${dossierHtml}
    </details>`;

    return `<div class="phase-console reveal">
      ${toolbarHtml}
      ${foldBar}
      <div class="console-grid layout-3pane">
        <aside class="pane-rail">
          <div class="pane-head"><span>SHOT LIST // 分镜序列</span><code class="mono">${vm.selectedScriptIdx + 1}/${allShots.length}</code></div>
          <div class="rail-scroll" id="scriptRail">${railHtml}</div>
        </aside>
        <section class="pane-monitor">
          <div class="monitor-top">
            <div class="card-id-wrap">
              <span class="card-code" id="scriptHeroCode">${esc(active.id)}</span>
              <span class="monitor-title" id="scriptHeroScene">${esc(active.scene || "")}</span>
              <span class="card-tc mono" id="scriptHeroMeta">${esc(active.timecode || "")} · ${esc(active.duration || "")}S · ${esc(active.shot_size || "")}</span>
            </div>
            <div class="tool-group">
              <button class="btn-mini" type="button" data-action="step-script" data-delta="-1" title="快捷键 ↑">${ICONS.chevronUp} 上一镜</button>
              <button class="btn-mini" type="button" data-action="step-script" data-delta="1" title="快捷键 ↓">${ICONS.chevronDown} 下一镜</button>
              <button class="btn-mini" type="button" id="scriptZoomBtn" data-action="lightbox" data-src="${esc(active.keyframe_src || "")}" data-cap="${esc(active.id)} · ${esc(active.scene || "")} (分镜关键帧)" data-meta="${esc(active.shot_size || "")} · ${esc(active.camera || "")}" ${active.keyframe_src ? "" : "disabled"}>${ICONS.expand} 全屏灯箱</button>
            </div>
          </div>
          <div class="monitor-canvas">
            <div class="viewport-frame" id="scriptHeroFrame">
              ${
                active.keyframe_src
                  ? `<img id="scriptHeroImg" src="${esc(active.keyframe_preview_src || active.keyframe_src)}" alt="${esc(active.id)} 分镜关键帧" decoding="async" data-action="lightbox" data-src="${esc(active.keyframe_src)}" data-cap="${esc(active.id)} · ${esc(active.scene || "")} (分镜关键帧)" data-meta="${esc(active.shot_size || "")} · ${esc(active.camera || "")}" />`
                  : `<div class="keyframe-pending-hero mono muted">KEYFRAME PENDING // 分镜文字确认后生成关键帧</div>`
              }
              ${renderOpticalGuide(vm.opticalGuideOn)}
            </div>
          </div>
          <div class="filmstrip-wrap">
            <div class="filmstrip-meta mono">
              <span>STORYBOARD TIMELINE // 全片分镜节奏条</span>
              <span>TOTAL ${Math.round(totalSec)}S · ${allShots.length} SHOTS</span>
            </div>
            <div class="filmstrip" id="scriptFilmstrip">${filmstripHtml}</div>
          </div>
        </section>
        <aside class="pane-inspector" id="scriptInspector">
          ${renderScriptInspectorInner(vm, active)}
        </aside>
      </div>
    </div>`;
  }

  const visibleShots = filterShots(vm, allShots);
  if (visibleShots.length === 0) {
    return `<div class="phase-flow reveal">${dossierHtml}${toolbarHtml}<div class="empty-panel">当前筛选条件下暂无镜头。</div></div>`;
  }

  // =========================================================================
  // VIEW 2: FULL-WIDTH SHOOTING SCRIPT TABLE (SHEET)
  // =========================================================================
  if (vm.scriptLayout === "sheet") {
    const rowsHtml = visibleShots
      .map((s) => {
        const dec = vm.getDecision(s.id, "script");
        return `<tr class="script-row" data-card="${esc(s.id)}" data-decision="${esc(dec)}">
          <td class="col-id mono">
            <div class="card-code">${esc(s.id)}</div>
            <div class="muted">${esc(s.timecode || "")}</div>
            <div class="tiny-tag">${esc(String(s.mode || "R2V").toUpperCase())}</div>
          </td>
          <td class="col-kf">
            ${
              s.keyframe_src
                ? `<button class="sheet-kf-btn" type="button" data-action="lightbox" data-src="${esc(s.keyframe_src)}" data-cap="${esc(s.id)} · ${esc(s.scene || "")} (分镜关键帧)" data-meta="${esc(s.shot_size || "")} · ${esc(s.camera || "")}">
                    <img src="${esc(s.keyframe_thumb_src || s.keyframe_preview_src || s.keyframe_src)}" alt="${esc(s.id)} Keyframe" loading="lazy" decoding="async" />
                  </button>`
                : `<div class="sheet-kf-empty mono">待生图</div>`
            }
          </td>
          <td class="col-scene">
            <div class="row-scene-title">${esc(s.scene || "")}</div>
            <div class="inline-pair">
              <input class="cell-input mono" data-edit="${esc(s.id)}" data-field="duration" value="${esc(vm.getEdit(s.id, "duration", s.duration))}" aria-label="时长" placeholder="秒" />
              <input class="cell-input" data-edit="${esc(s.id)}" data-field="shot_size" value="${esc(vm.getEdit(s.id, "shot_size", s.shot_size))}" aria-label="景别" placeholder="景别" />
            </div>
            <input class="cell-input" data-edit="${esc(s.id)}" data-field="camera" value="${esc(vm.getEdit(s.id, "camera", s.camera))}" aria-label="运镜" placeholder="运镜" />
          </td>
          <td class="col-text"><textarea class="cell-area" rows="3" data-edit="${esc(s.id)}" data-field="action">${esc(vm.getEdit(s.id, "action", s.action))}</textarea></td>
          <td class="col-text"><textarea class="cell-area" rows="3" data-edit="${esc(s.id)}" data-field="lighting">${esc(vm.getEdit(s.id, "lighting", s.lighting))}</textarea></td>
          <td class="col-text"><textarea class="cell-area" rows="3" data-edit="${esc(s.id)}" data-field="audio">${esc(vm.getEdit(s.id, "audio", s.audio))}</textarea></td>
          <td class="col-verdict">
            <input class="cell-input" data-note="${esc(s.id)}" value="${esc(vm.getNote(s.id, "script"))}" placeholder="审片批注..." />
            ${renderDecisionDock(vm, s.id, "script")}
          </td>
        </tr>`;
      })
      .join("");

    return `<div class="phase-flow reveal">${dossierHtml}${toolbarHtml}
      <div class="sheet-wrap">
        <table class="script-table">
          <thead>
            <tr>
              <th>镜号 / 时码</th>
              <th>关键帧 KEYFRAME</th>
              <th>场次 / 景别 / 运镜</th>
              <th>画面内容与动作</th>
              <th>光影与色彩氛围</th>
              <th>声音与环境拟音</th>
              <th>签核状态</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
    </div>`;
  }

  // =========================================================================
  // VIEW 3: FULL-BLEED 2D STORYBOARD CARD WALL (SUPPORTS ↑↓←→ GRID FOCUS)
  // =========================================================================
  const cardsHtml = visibleShots
    .map((s, idx) => {
      const dec = vm.getDecision(s.id, "script");
      const kfSlot = s.keyframe_src
        ? `<div class="media-wrap keyframe-slot">
            <img src="${esc(s.keyframe_preview_src || s.keyframe_src)}" alt="${esc(s.id)} 分镜关键帧" loading="lazy" decoding="async" data-action="lightbox" data-src="${esc(s.keyframe_src)}" data-cap="${esc(s.id)} · ${esc(s.scene || "")} (分镜关键帧)" data-meta="${esc(s.shot_size || "")} · ${esc(s.camera || "")}" />
            ${renderOpticalGuide(vm.opticalGuideOn)}
            <span class="kf-badge mono">KEYFRAME</span>
          </div>`
        : `<div class="media-wrap keyframe-pending">
            <span class="mono muted">KEYFRAME PENDING // 文字分镜确认后生成关键帧</span>
          </div>`;

      return `<article class="shot-card corners" data-grid-card="${idx}" data-card="${esc(s.id)}" data-decision="${esc(dec)}">
        <div class="card-head">
          <div class="card-id-wrap">
            <span class="card-code">${esc(s.id)}</span>
            <span class="card-title">${esc(s.scene || `镜头 ${idx + 1}`)}</span>
          </div>
          <span class="card-tc mono">${esc(s.timecode || "")} · ${esc(s.duration || "")}S · ${esc(String(s.mode || "R2V").toUpperCase())}</span>
        </div>
        <div class="card-body">
          ${kfSlot}
          <div class="field-row cols-3">
            <div class="field"><label>时长 (SEC)</label><input class="mono" data-edit="${esc(s.id)}" data-field="duration" value="${esc(vm.getEdit(s.id, "duration", s.duration))}" /></div>
            <div class="field"><label>景别 (SHOT SIZE)</label><input data-edit="${esc(s.id)}" data-field="shot_size" value="${esc(vm.getEdit(s.id, "shot_size", s.shot_size))}" /></div>
            <div class="field"><label>运镜 (CAMERA)</label><input data-edit="${esc(s.id)}" data-field="camera" value="${esc(vm.getEdit(s.id, "camera", s.camera))}" /></div>
          </div>
          <div class="field"><label>画面内容与动作</label><textarea rows="2" data-edit="${esc(s.id)}" data-field="action">${esc(vm.getEdit(s.id, "action", s.action))}</textarea></div>
          <div class="field-row cols-2">
            <div class="field"><label>光影与氛围</label><textarea rows="2" data-edit="${esc(s.id)}" data-field="lighting">${esc(vm.getEdit(s.id, "lighting", s.lighting))}</textarea></div>
            <div class="field"><label>声音与拟音</label><textarea rows="2" data-edit="${esc(s.id)}" data-field="audio">${esc(vm.getEdit(s.id, "audio", s.audio))}</textarea></div>
          </div>
          ${s.refs?.length ? `<div class="spec-pills">${s.refs.map((r) => `<span class="spec-pill">REF: ${esc(r)}</span>`).join("")}</div>` : ""}
          <input class="note-box" data-note="${esc(s.id)}" value="${esc(vm.getNote(s.id, "script"))}" placeholder="本镜导演修改批注（可选）..." />
          ${renderDecisionDock(vm, s.id, "script")}
        </div>
      </article>`;
    })
    .join("");

  return `<div class="phase-flow reveal">${dossierHtml}${toolbarHtml}<div class="fluid-grid cols-script" data-grid-nav="true">${cardsHtml}</div></div>`;
}
