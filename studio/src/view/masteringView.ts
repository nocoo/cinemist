import type { ScreeningRoomViewModel } from "../viewmodel/screeningRoomVM";
import { esc, ICONS, renderDecisionDock, renderOpticalGuide } from "./html";

export function renderMasteringView(vm: ScreeningRoomViewModel): string {
  const project = vm.envelope?.project;
  const delivery = project?.delivery ?? project?.cut;
  if (!project || !delivery) {
    return `<div class="empty-panel reveal">当前项目尚未进入母版交付阶段。</div>`;
  }

  const specs = Object.entries(delivery.specs ?? project.cut?.specs ?? {});
  const ledger = Object.entries(
    "ledger" in delivery && delivery.ledger ? delivery.ledger : {},
  );

  const toolbarHtml = `<div class="stage-toolbar">
    <div class="tool-group">
      <span class="cond tool-title">DI MASTERING &amp; ARCHIVE // 套底母版与发行交付</span>
    </div>
    <div class="tool-group">
      <button class="seg-btn${vm.opticalGuideOn ? " active" : ""}" type="button" data-action="toggle-guide">${ICONS.frameGuide} 2.39:1 光学辅助线</button>
    </div>
  </div>`;

  return `<div class="phase-flow reveal">
    ${toolbarHtml}
    <div class="console-grid layout-2pane mastering-top">
      <section class="pane-monitor">
        <div class="monitor-top">
          <div class="card-id-wrap">
            <span class="card-code">ONLINE MASTER // FINAL</span>
            <span class="monitor-title">《${esc(project.title || "")}》 套底高清母版终审</span>
          </div>
          <span class="tc-readout mono" id="masterTC">00:00:00:00</span>
        </div>
        <div class="monitor-canvas">
          <div class="viewport-frame">
            ${delivery.video_src ? `<video id="masterVideo" src="${esc(delivery.video_src)}" controls preload="metadata" playsinline></video>` : `<span class="mono muted">PENDING MASTER</span>`}
            ${renderOpticalGuide(vm.opticalGuideOn)}
          </div>
        </div>
        <div class="monitor-footer-box" data-card="MASTER_VIDEO" data-decision="${esc(vm.getDecision("MASTER_VIDEO", "mastering"))}">
          <div class="monitor-verdict-row">
            <input class="note-box" data-note="MASTER_VIDEO" value="${esc(vm.getNote("MASTER_VIDEO", "mastering"))}" placeholder="终审签核备注或后续精修事项..." />
            ${renderDecisionDock(vm, "MASTER_VIDEO", "mastering")}
          </div>
        </div>
      </section>
      <aside class="pane-inspector wide">
        <div class="inspector-stack">
          <div class="cell-head"><span>BROADCAST TECH QC // 技术质检指标</span><code class="mono">PASSED</code></div>
          <div class="qc-table">${specs
            .map(
              ([k, v]) =>
                `<div class="qc-row"><span class="mono muted">${esc(k)}</span><strong class="mono">${esc(v)}</strong></div>`,
            )
            .join("")}</div>
          ${
            ledger.length
              ? `<div class="cell-head" style="margin-top:8px;"><span>PRODUCTION LEDGER // 制片与算力台账</span><code class="mono">ARCHIVE</code></div>
                <div class="qc-table">${ledger
                  .map(
                    ([k, v]) =>
                      `<div class="qc-row"><span>${esc(k)}</span><strong class="mono cyan">${esc(v)}</strong></div>`,
                  )
                  .join("")}</div>`
              : ""
          }
        </div>
      </aside>
    </div>

    <div class="mastering-gallery">
      ${
        delivery.cover_src
          ? `<article class="shot-card corners" data-card="COVER_3X4" data-decision="${esc(vm.getDecision("COVER_3X4", "mastering"))}">
              <div class="card-head">
                <div class="card-id-wrap"><span class="card-code">KEY ART // 3:4</span><span class="card-title">最终发行海报封面</span></div>
                <span class="card-tc mono">1200×1600 · CLICK TO ZOOM</span>
              </div>
              <div class="card-body">
                <div class="media-wrap portrait-tall">
                  <img src="${esc(delivery.cover_preview_src || delivery.cover_src)}" alt="3:4 海报封面" loading="lazy" decoding="async" data-action="lightbox" data-src="${esc(delivery.cover_src)}" data-cap="最终发行海报封面 (3:4)" data-meta="1200×1600" />
                </div>
                <input class="note-box" data-note="COVER_3X4" value="${esc(vm.getNote("COVER_3X4", "mastering"))}" placeholder="海报归档备注..." />
                ${renderDecisionDock(vm, "COVER_3X4", "mastering")}
              </div>
            </article>`
          : ""
      }
      ${
        delivery.qa_sheet_src
          ? `<article class="shot-card corners" data-card="QA_SHEET" data-decision="${esc(vm.getDecision("QA_SHEET", "mastering"))}">
              <div class="card-head">
                <div class="card-id-wrap"><span class="card-code">QA CONTACT SHEET // 4×4</span><span class="card-title">全片 16 帧质检联系表</span></div>
                <span class="card-tc mono">FULL FILM CONTINUITY</span>
              </div>
              <div class="card-body">
                <div class="media-wrap">
                  <img src="${esc(delivery.qa_sheet_preview_src || delivery.qa_sheet_src)}" alt="4x4 质检联系表" loading="lazy" decoding="async" data-action="lightbox" data-src="${esc(delivery.qa_sheet_src)}" data-cap="全片 16 帧质检联系表 (4×4)" data-meta="CONTINUITY ARCHIVE" />
                </div>
                <input class="note-box" data-note="QA_SHEET" value="${esc(vm.getNote("QA_SHEET", "mastering"))}" placeholder="全片连贯性终审备注..." />
                ${renderDecisionDock(vm, "QA_SHEET", "mastering")}
              </div>
            </article>`
          : ""
      }
    </div>
  </div>`;
}
