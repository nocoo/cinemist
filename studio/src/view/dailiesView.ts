import { getDecisionOption } from "../model/phases";
import type { ShotItem } from "../model/types";
import type { ScreeningRoomViewModel } from "../viewmodel/screeningRoomVM";
import { esc, ICONS, renderDecisionDock, renderOpticalGuide } from "./html";

function shotStatusBadge(vm: ScreeningRoomViewModel, id: string): string {
  const dec = vm.getDecision(id, "dailies");
  const opt = getDecisionOption("dailies", dec);
  if (!opt)
    return `<span class="rail-badge mono" data-rail-st="${esc(id)}">待审</span>`;
  return `<span class="rail-badge mono tone-${opt.tone}" data-rail-st="${esc(id)}">${esc(opt.code)}</span>`;
}

export function renderDailiesSlateInner(
  vm: ScreeningRoomViewModel,
  shot: ShotItem,
): string {
  const dec = vm.getDecision(shot.id, "dailies");
  return `<div class="inspector-stack" data-card="${esc(shot.id)}" data-decision="${esc(dec)}">
    <div class="cell-head"><span>SHOT SLATE // 镜头场记与剪点</span><code class="mono">${esc(shot.timecode || "")} · ${esc(shot.duration || "")}S</code></div>
    <div class="inspector-title-block">
      <div class="card-code">${esc(shot.id)}</div>
      <h2 class="inspector-title">${esc(shot.scene || shot.id)}</h2>
    </div>
    <div class="spec-pills">
      <span class="spec-pill">${esc(String(shot.mode || "R2V").toUpperCase())}</span>
      ${shot.shot_size ? `<span class="spec-pill">${esc(shot.shot_size)}</span>` : ""}
      ${shot.camera ? `<span class="spec-pill">${esc(shot.camera)}</span>` : ""}
    </div>
    <p class="slate-beat">${esc(shot.action || "")}</p>
    ${shot.audio ? `<div class="slate-sub"><b>拟音：</b>${esc(shot.audio)}</div>` : ""}
    ${
      shot.keyframe_src || shot.ref_previews?.length
        ? `<div class="ref-compare-block">
            <div class="field-kicker mono">KEYFRAME &amp; LOOKDEV // 分镜关键帧与定妆母图对照（点击放大）</div>
            <div class="ref-strip">
              ${
                shot.keyframe_src
                  ? `<button class="ref-thumb kf-thumb" type="button" data-action="lightbox" data-src="${esc(shot.keyframe_src)}" data-cap="${esc(shot.id)} 分镜关键帧 · ${esc(shot.scene || "")}" data-meta="STORYBOARD KEYFRAME">
                      <img src="${esc(shot.keyframe_thumb_src || shot.keyframe_src)}" alt="" loading="lazy" decoding="async" />
                      <span>KEYFRAME</span>
                    </button>`
                  : ""
              }
              ${(shot.ref_previews ?? [])
                .map(
                  (
                    rp,
                  ) => `<button class="ref-thumb" type="button" data-action="lightbox" data-src="${esc(rp.src)}" data-cap="${esc(shot.id)} 定妆母图对照 · ${esc(rp.id)}" data-meta="LOOKDEV ANCHOR">
                    <img src="${esc(rp.thumb_src || rp.src)}" alt="" loading="lazy" decoding="async" />
                    <span>${esc(rp.id)}</span>
                  </button>`,
                )
                .join("")}
            </div>
          </div>`
        : ""
    }
    <div class="field-row cols-3">
      <div class="field"><label>入点 IN (S)</label><input class="mono" data-edit="${esc(shot.id)}" data-field="trim_start" value="${esc(vm.getEdit(shot.id, "trim_start", shot.trim_start ?? 0.05))}" /></div>
      <div class="field"><label>出点 OUT (S)</label><input class="mono" data-edit="${esc(shot.id)}" data-field="trim_end" value="${esc(vm.getEdit(shot.id, "trim_end", shot.trim_end ?? shot.duration ?? ""))}" /></div>
      <div class="field"><label>叠化 XFADE</label><input class="mono" data-edit="${esc(shot.id)}" data-field="xfade_after" value="${esc(vm.getEdit(shot.id, "xfade_after", shot.xfade_after ?? 0.25))}" /></div>
    </div>
    <input class="note-box" data-note="${esc(shot.id)}" value="${esc(vm.getNote(shot.id, "dailies"))}" placeholder="填写重拍、剪点微调或拟音修正意见..." />
    ${renderDecisionDock(vm, shot.id, "dailies")}
  </div>`;
}

export function renderDailiesView(vm: ScreeningRoomViewModel): string {
  const shots = vm.envelope?.project.shots ?? [];
  const playable = vm.getPlayableShots();
  if (shots.length === 0) {
    return `<div class="empty-panel reveal">当前项目尚未写入镜头样片。</div>`;
  }

  const toolbarHtml = `<div class="stage-toolbar">
    <div class="tool-group">
      <span class="cond tool-title">DAILIES SCREENING // 每日样片 (${playable.length}/${shots.length} 镜可播)</span>
    </div>
    <div class="tool-group">
      <button class="seg-btn${vm.opticalGuideOn ? " active" : ""}" type="button" data-action="toggle-guide">${ICONS.frameGuide} 2.39:1 光学辅助线</button>
      <div class="seg-group" role="tablist" aria-label="样片视图">
        <button class="seg-btn${vm.dailiesLayout === "console" ? " active" : ""}" type="button" data-action="dailies-layout" data-val="console">${ICONS.console} 连播审片台</button>
        <button class="seg-btn${vm.dailiesLayout === "wall" ? " active" : ""}" type="button" data-action="dailies-layout" data-val="wall">${ICONS.grid} 样片墙</button>
      </div>
    </div>
  </div>`;

  if (vm.dailiesLayout === "wall" || playable.length === 0) {
    const cards = shots
      .map((s, idx) => {
        const dec = vm.getDecision(s.id, "dailies");
        const vsrc = s.hd_src || s.clip_src;
        return `<article class="shot-card corners" data-grid-card="${idx}" data-card="${esc(s.id)}" data-decision="${esc(dec)}">
          <div class="card-head">
            <div class="card-id-wrap">
              <span class="card-code">${esc(s.id)}</span>
              <span class="card-title">${esc(s.scene || "")}</span>
            </div>
            <span class="card-tc mono">${esc(s.timecode || "")} · ${esc(s.duration || "")}S</span>
          </div>
          <div class="card-body">
            <div class="media-wrap">
              ${vsrc ? `<video src="${esc(vsrc)}" controls preload="metadata" playsinline></video>` : `<span class="mono muted">PENDING CLIP</span>`}
              ${renderOpticalGuide(vm.opticalGuideOn)}
            </div>
            <p class="slate-beat compact">${esc(s.action || "")}</p>
            ${
              s.ref_previews?.length
                ? `<div class="ref-strip">${s.ref_previews
                    .map(
                      (
                        rp,
                      ) => `<button class="ref-thumb" type="button" data-action="lightbox" data-src="${esc(rp.src)}" data-cap="${esc(s.id)} 定妆母图 · ${esc(rp.id)}">
                        <img src="${esc(rp.thumb_src || rp.src)}" alt="" loading="lazy" decoding="async" /><span>${esc(rp.id)}</span>
                      </button>`,
                    )
                    .join("")}</div>`
                : ""
            }
            <div class="field-row cols-3">
              <div class="field"><label>入点 IN</label><input class="mono" data-edit="${esc(s.id)}" data-field="trim_start" value="${esc(vm.getEdit(s.id, "trim_start", s.trim_start ?? 0.05))}" /></div>
              <div class="field"><label>出点 OUT</label><input class="mono" data-edit="${esc(s.id)}" data-field="trim_end" value="${esc(vm.getEdit(s.id, "trim_end", s.trim_end ?? s.duration ?? ""))}" /></div>
              <div class="field"><label>叠化 XFADE</label><input class="mono" data-edit="${esc(s.id)}" data-field="xfade_after" value="${esc(vm.getEdit(s.id, "xfade_after", s.xfade_after ?? 0.25))}" /></div>
            </div>
            <input class="note-box" data-note="${esc(s.id)}" value="${esc(vm.getNote(s.id, "dailies"))}" placeholder="填写重拍、剪点或拟音意见..." />
            ${renderDecisionDock(vm, s.id, "dailies")}
          </div>
        </article>`;
      })
      .join("");
    return `<div class="phase-flow reveal">${toolbarHtml}<div class="fluid-grid cols-wall" data-grid-nav="true">${cards}</div></div>`;
  }

  const active = playable[vm.selectedDailiesIdx] ?? playable[0];
  const activeSrc = active.hd_src || active.clip_src || "";
  const totalSec =
    playable.reduce((acc, s) => acc + (Number(s.duration) || 6), 0) || 1;

  const filmstripHtml = playable
    .map((s, idx) => {
      const weight = Math.max(1, Number(s.duration) || 6);
      const dec = vm.getDecision(s.id, "dailies");
      const opt = getDecisionOption("dailies", dec);
      return `<button class="fs-cell${idx === vm.selectedDailiesIdx ? " active" : ""}" type="button" data-action="select-dailies" data-idx="${idx}" data-fs-id="${esc(s.id)}" data-tone="${opt?.tone ?? ""}" style="flex:${weight} 1 0;min-width:0;" title="${esc(s.id)} · ${esc(s.scene || "")} (${esc(s.duration || "")}s)">
        <span>${esc(s.id.replace(/^SHOT_/, ""))}</span>
      </button>`;
    })
    .join("");

  const railHtml = playable
    .map(
      (
        s,
        idx,
      ) => `<button class="rail-item${idx === vm.selectedDailiesIdx ? " active" : ""}" type="button" data-action="select-dailies" data-idx="${idx}" data-rail-id="${esc(s.id)}">
        ${s.keyframe_thumb_src || s.keyframe_src || s.ref_previews?.[0]?.thumb_src || s.ref_previews?.[0]?.src ? `<img class="rail-thumb" src="${esc(s.keyframe_thumb_src || s.keyframe_src || s.ref_previews?.[0]?.thumb_src || s.ref_previews?.[0]?.src)}" alt="" loading="lazy" decoding="async" />` : `<div class="rail-thumb empty"></div>`}
        <div class="rail-info">
          <div class="rail-id">${esc(s.id)} · ${esc(s.duration || "")}S</div>
          <div class="rail-sub">${esc(s.scene || "")}</div>
        </div>
        ${shotStatusBadge(vm, s.id)}
      </button>`,
    )
    .join("");

  return `<div class="phase-console reveal">
    ${toolbarHtml}
    <div class="console-grid layout-3pane dailies-split">
      <aside class="pane-rail">
        <div class="pane-head"><span>REEL QUEUE // 样片序列</span><code class="mono">${vm.selectedDailiesIdx + 1}/${playable.length}</code></div>
        <div class="rail-scroll" id="dailiesRail">${railHtml}</div>
      </aside>
      <section class="pane-monitor">
        <div class="monitor-top">
          <div class="card-id-wrap">
            <span class="card-code" id="dailiesCode">${esc(active.id)}</span>
            <span class="monitor-title" id="dailiesScene">${esc(active.scene || "")}</span>
          </div>
          <div class="tool-group">
            <span class="tc-readout mono" id="dailiesTC">00:00:00:00</span>
            <button class="btn-mini" type="button" data-action="step-dailies" data-delta="-1" title="快捷键 ↑ 上一镜">${ICONS.chevronUp}</button>
            <button class="btn-mini" type="button" data-action="step-dailies" data-delta="1" title="快捷键 ↓ 下一镜">${ICONS.chevronDown}</button>
            <button class="btn-mini signal" type="button" data-action="play-reel">${ICONS.play} 从第 1 镜连播</button>
          </div>
        </div>
        <div class="monitor-canvas">
          <div class="viewport-frame">
            <video id="dailiesPlayer" src="${esc(activeSrc)}" controls preload="metadata" playsinline></video>
            ${renderOpticalGuide(vm.opticalGuideOn)}
          </div>
        </div>
        <div class="filmstrip-wrap">
          <div class="filmstrip-meta mono">
            <span>OPTICAL TIMELINE // 全片比例时间轴</span>
            <span>TOTAL ${Math.round(totalSec)}S · ${playable.length} SHOTS</span>
          </div>
          <div class="filmstrip" id="dailiesFilmstrip">${filmstripHtml}</div>
        </div>
      </section>
      <aside class="pane-inspector" id="dailiesInspector">
        ${renderDailiesSlateInner(vm, active)}
      </aside>
    </div>
  </div>`;
}
