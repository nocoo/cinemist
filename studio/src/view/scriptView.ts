import { getPrimaryApproveValue } from "../model/phases";
import type { ShotItem } from "../model/types";
import type { ScreeningRoomViewModel } from "../viewmodel/screeningRoomVM";
import { esc, ICONS, renderDecisionDock } from "./html";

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

export function renderScriptView(vm: ScreeningRoomViewModel): string {
  const project = vm.envelope?.project;
  if (!project) return "";

  const allShots = project.shots ?? [];
  const visibleShots = filterShots(vm, allShots);
  const models = Object.entries(project.models ?? {});

  const dossierHtml = `<section class="dossier-strip">
    <div class="dossier-cell">
      <div class="cell-head"><span>STORY LOGLINE // 故事梗概</span><code class="mono">${esc(project.dialogue_mode || "CINEMA")}</code></div>
      <p class="dossier-copy">${esc(project.logline || project.intent || "")}</p>
      <div class="spec-pills">
        <span class="spec-pill">总镜数 ${allShots.length}</span>
        <span class="spec-pill">美术资产 ${(project.assets ?? []).length}</span>
        <span class="spec-pill">目标片长 ${esc(project.duration_target || "—")}</span>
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

  const toolbarHtml = `<div class="stage-toolbar">
    <div class="tool-group">
      <span class="cond tool-title">SHOT LIST // 分镜头脚本</span>
      <div class="seg-group" role="tablist" aria-label="分镜筛选">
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
      </div>
    </div>
    <div class="tool-group">
      <div class="seg-group" role="tablist" aria-label="视图模式">
        <button class="seg-btn${vm.scriptLayout === "grid" ? " active" : ""}" type="button" data-action="script-layout" data-val="grid">${ICONS.grid} 分镜墙</button>
        <button class="seg-btn${vm.scriptLayout === "sheet" ? " active" : ""}" type="button" data-action="script-layout" data-val="sheet">${ICONS.sheet} 分镜表</button>
      </div>
    </div>
  </div>`;

  if (visibleShots.length === 0) {
    return `<div class="phase-flow reveal">${dossierHtml}${toolbarHtml}<div class="empty-panel">当前筛选条件下暂无镜头。</div></div>`;
  }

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

  const cardsHtml = visibleShots
    .map((s, idx) => {
      const dec = vm.getDecision(s.id, "script");
      return `<article class="shot-card corners" data-card="${esc(s.id)}" data-decision="${esc(dec)}">
        <div class="card-head">
          <div class="card-id-wrap">
            <span class="card-code">${esc(s.id)}</span>
            <span class="card-title">${esc(s.scene || `镜头 ${idx + 1}`)}</span>
          </div>
          <span class="card-tc mono">${esc(s.timecode || "")} · ${esc(s.duration || "")}S · ${esc(String(s.mode || "R2V").toUpperCase())}</span>
        </div>
        <div class="card-body">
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

  return `<div class="phase-flow reveal">${dossierHtml}${toolbarHtml}<div class="fluid-grid cols-script">${cardsHtml}</div></div>`;
}
