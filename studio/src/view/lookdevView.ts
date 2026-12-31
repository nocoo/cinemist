import { getDecisionOption } from "../model/phases";
import type { LookdevAsset } from "../model/types";
import type { ScreeningRoomViewModel } from "../viewmodel/screeningRoomVM";
import { esc, ICONS, renderDecisionDock, renderOpticalGuide } from "./html";

function statusTag(vm: ScreeningRoomViewModel, id: string): string {
  const dec = vm.getDecision(id, "lookdev");
  const opt = getDecisionOption("lookdev", dec);
  if (!opt)
    return `<span class="rail-badge mono" data-rail-st="${esc(id)}">待审</span>`;
  return `<span class="rail-badge mono tone-${opt.tone}" data-rail-st="${esc(id)}">${esc(opt.code)}</span>`;
}

export function renderLookdevInspectorInner(
  vm: ScreeningRoomViewModel,
  asset: LookdevAsset,
): string {
  const dec = vm.getDecision(asset.id, "lookdev");
  return `<div class="inspector-stack" data-card="${esc(asset.id)}" data-decision="${esc(dec)}">
    <div class="cell-head"><span>LOOKDEV SLATE // 资产信息</span><code class="mono">${esc(asset.aspect || "16:9")}</code></div>
    <div class="inspector-title-block">
      <div class="card-code">${esc(asset.id)}</div>
      <h2 class="inspector-title">${esc(asset.role || asset.id)}</h2>
    </div>
    <div class="spec-pills">
      <span class="spec-pill">${esc(asset.model || "Nano Banana 3")}</span>
      <span class="spec-pill">${asset.refs?.length ? `派生参考 ${asset.refs.length} 项` : "原始定调母图"}</span>
    </div>
    ${
      asset.refs?.length
        ? `<div class="spec-pills">${asset.refs.map((r) => `<span class="spec-pill accent">REF: ${esc(r)}</span>`).join("")}</div>`
        : ""
    }
    <div class="field">
      <label>美术与定妆批注</label>
      <textarea rows="3" class="note-box" data-note="${esc(asset.id)}" placeholder="记录骨相、服装色相、光影比例、透视或手写字形微调意见...">${esc(vm.getNote(asset.id, "lookdev"))}</textarea>
    </div>
    ${renderDecisionDock(vm, asset.id, "lookdev")}
    ${
      asset.prompt
        ? `<details class="prompt-disc" open>
            <summary class="mono">PROMPT // 生成提示词原文</summary>
            <pre class="prompt-pre">${esc(asset.prompt)}</pre>
          </details>`
        : ""
    }
  </div>`;
}

export function renderLookdevView(vm: ScreeningRoomViewModel): string {
  const assets = vm.envelope?.project.assets ?? [];
  if (assets.length === 0) {
    return `<div class="empty-panel reveal">当前项目尚未写入美术定妆或关键帧资产（assets）。</div>`;
  }

  const toolbarHtml = `<div class="stage-toolbar">
    <div class="tool-group">
      <span class="cond tool-title">LOOKDEV &amp; KEYFRAMES // 视觉定调母图 (${assets.length} 张)</span>
    </div>
    <div class="tool-group">
      <button class="seg-btn${vm.opticalGuideOn ? " active" : ""}" type="button" data-action="toggle-guide">${ICONS.frameGuide} 2.39:1 光学辅助线</button>
      <div class="seg-group" role="tablist" aria-label="监看模式">
        <button class="seg-btn${vm.lookdevLayout === "console" ? " active" : ""}" type="button" data-action="lookdev-layout" data-val="console">${ICONS.console} 审片监看台</button>
        <button class="seg-btn${vm.lookdevLayout === "wall" ? " active" : ""}" type="button" data-action="lookdev-layout" data-val="wall">${ICONS.grid} 图墙全览</button>
      </div>
    </div>
  </div>`;

  if (vm.lookdevLayout === "wall") {
    const cards = assets
      .map((a, idx) => {
        const dec = vm.getDecision(a.id, "lookdev");
        return `<article class="shot-card corners" data-grid-card="${idx}" data-card="${esc(a.id)}" data-decision="${esc(dec)}">
          <div class="card-head">
            <div class="card-id-wrap">
              <span class="card-code">${esc(a.id)}</span>
              <span class="card-title">${esc(a.role || "")}</span>
            </div>
            <span class="card-tc mono">${esc(a.model || "NANO BANANA 3")}</span>
          </div>
          <div class="card-body">
            <div class="media-wrap">
              ${
                a.src
                  ? `<img src="${esc(a.preview_src || a.src)}" alt="${esc(a.id)}" loading="lazy" decoding="async" data-action="lightbox" data-src="${esc(a.src)}" data-cap="${esc(a.id)} · ${esc(a.role || "")}" data-meta="${esc(a.model || "")}" />`
                  : `<span class="mono muted">PENDING PLATE</span>`
              }
              ${renderOpticalGuide(vm.opticalGuideOn)}
            </div>
            ${a.refs?.length ? `<div class="spec-pills">${a.refs.map((r) => `<span class="spec-pill">REF: ${esc(r)}</span>`).join("")}</div>` : ""}
            ${a.prompt ? `<details class="prompt-disc"><summary class="mono">PROMPT // 生成提示词</summary><pre class="prompt-pre">${esc(a.prompt)}</pre></details>` : ""}
            <input class="note-box" data-note="${esc(a.id)}" value="${esc(vm.getNote(a.id, "lookdev"))}" placeholder="填写重绘或定妆调整意见..." />
            ${renderDecisionDock(vm, a.id, "lookdev")}
          </div>
        </article>`;
      })
      .join("");
    return `<div class="phase-flow reveal">${toolbarHtml}<div class="fluid-grid cols-wall" data-grid-nav="true">${cards}</div></div>`;
  }

  const active = assets[vm.selectedLookdevIdx] ?? assets[0];

  const railHtml = assets
    .map(
      (
        a,
        idx,
      ) => `<button class="rail-item${idx === vm.selectedLookdevIdx ? " active" : ""}" type="button" data-action="select-lookdev" data-idx="${idx}" data-rail-id="${esc(a.id)}">
        ${a.thumb_src || a.src ? `<img class="rail-thumb" src="${esc(a.thumb_src || a.src)}" alt="" loading="lazy" decoding="async" />` : `<div class="rail-thumb empty"></div>`}
        <div class="rail-info">
          <div class="rail-id">${esc(a.id)}</div>
          <div class="rail-sub">${esc(a.role || "")}</div>
        </div>
        ${statusTag(vm, a.id)}
      </button>`,
    )
    .join("");

  return `<div class="phase-console reveal">
    ${toolbarHtml}
    <div class="console-grid layout-3pane">
      <aside class="pane-rail">
        <div class="pane-head"><span>ASSET REEL // 定妆序列</span><code class="mono">${vm.selectedLookdevIdx + 1}/${assets.length}</code></div>
        <div class="rail-scroll" id="lookdevRail">${railHtml}</div>
      </aside>
      <section class="pane-monitor">
        <div class="monitor-top">
          <div class="card-id-wrap">
            <span class="card-code" id="lookdevHeroCode">${esc(active.id)}</span>
            <span class="monitor-title" id="lookdevHeroRole">${esc(active.role || "")}</span>
          </div>
          <div class="tool-group">
            <button class="btn-mini" type="button" data-action="step-lookdev" data-delta="-1" title="快捷键 ↑">${ICONS.chevronUp} 上一张</button>
            <button class="btn-mini" type="button" data-action="step-lookdev" data-delta="1" title="快捷键 ↓">${ICONS.chevronDown} 下一张</button>
            <button class="btn-mini" type="button" id="lookdevZoomBtn" data-action="lightbox" data-src="${esc(active.src || "")}" data-cap="${esc(active.id)} · ${esc(active.role || "")}" data-meta="${esc(active.model || "")}">${ICONS.expand} 全屏灯箱</button>
          </div>
        </div>
        <div class="monitor-canvas">
          <div class="viewport-frame">
            ${
              active.src
                ? `<img id="lookdevHeroImg" src="${esc(active.preview_src || active.src)}" alt="${esc(active.id)}" decoding="async" data-action="lightbox" data-src="${esc(active.src)}" data-cap="${esc(active.id)} · ${esc(active.role || "")}" data-meta="${esc(active.model || "")}" />`
                : `<span class="mono muted">PENDING PLATE</span>`
            }
            ${renderOpticalGuide(vm.opticalGuideOn)}
          </div>
        </div>
      </section>
      <aside class="pane-inspector" id="lookdevInspector">
        ${renderLookdevInspectorInner(vm, active)}
      </aside>
    </div>
  </div>`;
}
