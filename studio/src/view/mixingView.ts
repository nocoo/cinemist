import type { ScreeningRoomViewModel } from "../viewmodel/screeningRoomVM";
import { esc, ICONS, renderDecisionDock, renderOpticalGuide } from "./html";

export function renderMixingView(vm: ScreeningRoomViewModel): string {
  const project = vm.envelope?.project;
  const cut = project?.cut;
  if (!project || !cut) {
    return `<div class="empty-panel reveal">当前项目尚未输出精剪合版或音轨分轨文件。</div>`;
  }

  const stems = cut.stems ?? [];
  const specs = Object.entries(cut.specs ?? {});

  const toolbarHtml = `<div class="stage-toolbar">
    <div class="tool-group">
      <span class="cond tool-title">FINE CUT &amp; SOUND MIX // 精剪合版与多轨混录</span>
    </div>
    <div class="tool-group">
      <button class="seg-btn${vm.opticalGuideOn ? " active" : ""}" type="button" data-action="toggle-guide">${ICONS.frameGuide} 2.39:1 光学辅助线</button>
    </div>
  </div>`;

  const stemsHtml = stems
    .map(
      (s) => `<div class="stem-card" data-stem-card="${esc(s.id)}">
        <div class="stem-top">
          <span class="stem-label">${esc(s.label || s.id)}</span>
          <span class="eq-bars" aria-hidden="true"><i></i><i></i><i></i><i></i></span>
        </div>
        ${s.src ? `<audio src="${esc(s.src)}" controls preload="metadata" data-stem-audio="${esc(s.id)}"></audio>` : `<span class="mono muted">PENDING WAV</span>`}
      </div>`,
    )
    .join("");

  const packHtml = `<div class="pack-mini-grid">
    ${
      cut.cover_src
        ? `<article class="pack-card" data-card="COVER_3X4" data-decision="${esc(vm.getDecision("COVER_3X4", "mixing"))}">
            <div class="cell-head"><span>POSTER // 3:4 发行海报</span><code class="mono">ZOOM</code></div>
            <div class="pack-thumb portrait">
              <img src="${esc(cut.cover_preview_src || cut.cover_src)}" alt="3:4 海报" loading="lazy" decoding="async" data-action="lightbox" data-src="${esc(cut.cover_src)}" data-cap="3:4 发行海报封面" data-meta="1200×1600" />
            </div>
            <input class="note-box" data-note="COVER_3X4" value="${esc(vm.getNote("COVER_3X4", "mixing"))}" placeholder="海报截帧、标题排版意见..." />
            ${renderDecisionDock(vm, "COVER_3X4", "mixing")}
          </article>`
        : ""
    }
    ${
      cut.qa_sheet_src
        ? `<article class="pack-card" data-card="QA_SHEET" data-decision="${esc(vm.getDecision("QA_SHEET", "mixing"))}">
            <div class="cell-head"><span>CONTACT SHEET // 4×4 抽帧检视</span><code class="mono">16 FRAMES</code></div>
            <div class="pack-thumb landscape">
              <img src="${esc(cut.qa_sheet_preview_src || cut.qa_sheet_src)}" alt="4x4 抽帧检视表" loading="lazy" decoding="async" data-action="lightbox" data-src="${esc(cut.qa_sheet_src)}" data-cap="全片 4×4 抽帧检视表" data-meta="CONTINUITY QA" />
            </div>
            <input class="note-box" data-note="QA_SHEET" value="${esc(vm.getNote("QA_SHEET", "mixing"))}" placeholder="光色连贯性或尾卡核验意见..." />
            ${renderDecisionDock(vm, "QA_SHEET", "mixing")}
          </article>`
        : ""
    }
  </div>`;

  return `<div class="phase-console reveal">
    ${toolbarHtml}
    <div class="console-grid layout-2pane">
      <section class="pane-monitor">
        <div class="monitor-top">
          <div class="card-id-wrap">
            <span class="card-code">FINE CUT // 24FPS</span>
            <span class="monitor-title">《${esc(project.title || "")}》 精剪合版监看</span>
          </div>
          <span class="tc-readout mono" id="masterTC">00:00:00:00</span>
        </div>
        <div class="monitor-canvas">
          <div class="viewport-frame">
            ${cut.video_src ? `<video id="masterVideo" src="${esc(cut.video_src)}" controls preload="metadata" playsinline></video>` : `<span class="mono muted">PENDING MASTER VIDEO</span>`}
            ${renderOpticalGuide(vm.opticalGuideOn)}
          </div>
        </div>
        <div class="monitor-footer-box" data-card="MASTER_VIDEO" data-decision="${esc(vm.getDecision("MASTER_VIDEO", "mixing"))}">
          ${specs.length ? `<div class="spec-pills">${specs.map(([k, v]) => `<span class="spec-pill">${esc(k)}: ${esc(v)}</span>`).join("")}</div>` : ""}
          <div class="monitor-verdict-row">
            <input class="note-box" data-note="MASTER_VIDEO" value="${esc(vm.getNote("MASTER_VIDEO", "mixing"))}" placeholder="填写精剪节奏、转场、调色或字幕修订意见..." />
            ${renderDecisionDock(vm, "MASTER_VIDEO", "mixing")}
          </div>
        </div>
      </section>
      <aside class="pane-inspector wide">
        <div class="inspector-stack">
          <div class="cell-head"><span>AUDIO STEMS // 互斥独奏监听</span><code class="mono">48KHZ WAV</code></div>
          <div class="stem-rack">${stemsHtml || `<div class="muted">暂无独立分轨文件</div>`}</div>
          ${
            stems.length
              ? `<div class="stem-verdict" data-card="AUDIO_STEMS" data-decision="${esc(vm.getDecision("AUDIO_STEMS", "mixing"))}">
                  <input class="note-box" data-note="AUDIO_STEMS" value="${esc(vm.getNote("AUDIO_STEMS", "mixing"))}" placeholder="填写配乐电平、闪避或环境拟音混录意见..." />
                  ${renderDecisionDock(vm, "AUDIO_STEMS", "mixing")}
                </div>`
              : ""
          }
          ${packHtml}
        </div>
      </aside>
    </div>
  </div>`;
}
