import { PHASES } from "../model/phases";
import type { CatalogIssueSummary } from "../model/types";
import type { ScreeningRoomViewModel } from "../viewmodel/screeningRoomVM";
import { esc, ICONS } from "./html";

const STATUS_LABELS: Record<
  string,
  { label: string; code: string; tone: string }
> = {
  mastered: { label: "母版已成片", code: "MASTERED", tone: "ok" },
  mixing: { label: "精剪混录中", code: "MIXING", tone: "info" },
  dailies: { label: "样片拍摄中", code: "DAILIES", tone: "warn" },
  casting: { label: "音色定角中", code: "CASTING", tone: "info" },
  lookdev: { label: "视觉定调中", code: "LOOKDEV", tone: "warn" },
  preprod: { label: "剧作筹备中", code: "PRE-PROD", tone: "muted" },
};

function getStatusBadge(status: string): {
  label: string;
  code: string;
  tone: string;
} {
  return (
    STATUS_LABELS[status] ?? {
      label: status,
      code: status.toUpperCase(),
      tone: "muted",
    }
  );
}

function filterIssues(
  vm: ScreeningRoomViewModel,
  issues: CatalogIssueSummary[],
): CatalogIssueSummary[] {
  const q = vm.lobbyQuery.trim().toLowerCase();
  return issues.filter((item) => {
    if (vm.lobbyFilter === "mastered" && item.status !== "mastered")
      return false;
    if (vm.lobbyFilter === "in_progress" && item.status === "mastered")
      return false;
    if (!q) return true;
    const hay = [
      item.issueNumber,
      item.id,
      item.title,
      item.englishTitle,
      item.logline,
      item.date,
      ...item.tags,
      ...Object.values(item.models),
    ]
      .join(" ")
      .toLowerCase();
    return hay.includes(q);
  });
}

function renderShowcaseCard(item: CatalogIssueSummary): string {
  const badge = getStatusBadge(item.status);
  const specEntries = Object.entries(item.specs);
  const ledgerEntries = Object.entries(item.ledger);
  const modelEntries = Object.entries(item.models);
  const readyPhases = PHASES.filter((p) => item.availability[p.key]).length;

  return `<article class="issue-showcase corners">
    <button class="poster-stage" type="button" data-action="open-issue" data-issue="${esc(item.id)}" data-phase="script" aria-label="进入《${esc(item.title)}》审片室">
      ${
        item.posterThumbUrl || item.posterUrl
          ? `<img class="poster-art" src="${esc(item.posterThumbUrl || item.posterUrl)}" alt="《${esc(item.title)}》院线版竖版海报" decoding="async" />`
          : `<div class="poster-placeholder">
              <span class="cond">NO.${esc(item.issueNumber)}</span>
              <strong>《${esc(item.title)}》</strong>
              <span class="mono muted">3:4 POSTER PENDING</span>
            </div>`
      }
      <div class="poster-overlay">
        <span class="poster-issue-tag cond">NO.${esc(item.issueNumber)}</span>
        <span class="poster-enter-pill mono">点击海报进入审片室 →</span>
      </div>
    </button>

    <div class="issue-dossier">
      <div class="dossier-top-row">
        <div class="issue-meta-strip mono">
          <span class="issue-no-chip">ISSUE NO.${esc(item.issueNumber)}</span>
          ${item.date ? `<span class="meta-dot"></span><span>${esc(item.date)}</span>` : ""}
          <span class="meta-dot"></span>
          <span class="status-pill tone-${badge.tone}">${esc(badge.label)} · ${badge.code}</span>
          <span class="meta-dot"></span>
          <span>工序就绪 ${readyPhases}/${PHASES.length}</span>
        </div>
        <span class="mono muted">DIR // ${esc(item.dirName)}/project.json</span>
      </div>

      <div class="issue-heading">
        <div>
          <h2 class="issue-title">《${esc(item.title)}》</h2>
          ${item.englishTitle ? `<div class="issue-en mono">${esc(item.englishTitle)}</div>` : ""}
        </div>
        ${
          item.tags.length
            ? `<div class="tag-row">${item.tags.map((t) => `<span class="tag-chip">${esc(t)}</span>`).join("")}</div>`
            : ""
        }
      </div>

      <p class="issue-logline">${esc(item.logline)}</p>

      <div class="tech-matrix">
        <div class="tech-cell"><span class="mono muted">片长 RUNTIME</span><strong class="mono">${esc(item.durationTarget)}</strong></div>
        <div class="tech-cell"><span class="mono muted">画幅与帧率</span><strong class="mono">${esc(item.aspect)} · ${item.fps}.000 FPS</strong></div>
        <div class="tech-cell"><span class="mono muted">叙事形态</span><strong>${esc(item.dialogueMode || "电影短片")}</strong></div>
        <div class="tech-cell"><span class="mono muted">镜数 / 样片</span><strong class="mono">${item.counts.clipsReady}/${item.counts.shots} SHOTS</strong></div>
        <div class="tech-cell"><span class="mono muted">分镜关键帧</span><strong class="mono">${item.counts.keyframesReady}/${item.counts.shots} KEYFRAMES</strong></div>
        <div class="tech-cell"><span class="mono muted">视觉定调母图</span><strong class="mono">${item.counts.assetsReady}/${item.counts.assets} PLATES</strong></div>
        <div class="tech-cell"><span class="mono muted">无损音频分轨</span><strong class="mono">${item.counts.stemsReady} STEMS · 48KHZ</strong></div>
        ${specEntries
          .slice(0, 1)
          .map(
            ([k, v]) =>
              `<div class="tech-cell"><span class="mono muted">${esc(k)}</span><strong class="mono">${esc(v)}</strong></div>`,
          )
          .join("")}
      </div>

      <div class="dossier-lower-grid">
        <div class="dossier-subbox">
          <div class="cell-head"><span>COLOR SCRIPT // 色彩锚点</span><code class="mono">LUT</code></div>
          <div class="lut-list">${item.palette
            .map(
              (c) => `<div class="lut-row">
                <span class="lut-name"><span class="lut-chip" style="background:${esc(c.hex)}"></span>${esc(c.name)}</span>
                <span class="mono muted">${esc(c.hex)}</span>
              </div>`,
            )
            .join("")}</div>
        </div>

        <div class="dossier-subbox">
          <div class="cell-head"><span>MODELS &amp; LEDGER // 技术引擎与制片台账</span><code class="mono">SPECS</code></div>
          <div class="spec-pills">${modelEntries
            .map(
              ([k, v]) =>
                `<span class="spec-pill">${esc(k.toUpperCase())}: ${esc(String(v).replace(/\s*\([^)]*\)/g, ""))}</span>`,
            )
            .join("")}</div>
          ${
            ledgerEntries.length
              ? `<div class="ledger-compact">${ledgerEntries
                  .slice(0, 4)
                  .map(
                    ([k, v]) =>
                      `<div class="ledger-line"><span>${esc(k)}</span><strong class="mono cyan">${esc(v)}</strong></div>`,
                  )
                  .join("")}</div>`
              : ""
          }
        </div>
      </div>

      <div class="issue-actions-bar">
        <div class="quick-phases">
          <span class="mono muted" style="font-size:10.5px;">直达工序:</span>
          ${PHASES.map((ph) => {
            const avail = item.availability[ph.key];
            return `<button class="phase-jump-btn${avail ? "" : " disabled"}" type="button" data-action="open-issue" data-issue="${esc(item.id)}" data-phase="${ph.key}" ${avail ? "" : "disabled"}>
              <span class="cond">${ph.index}</span> ${esc(ph.shortLabel)}
            </button>`;
          }).join("")}
        </div>
        <button class="btn btn-signal" type="button" data-action="open-issue" data-issue="${esc(item.id)}" data-phase="script">
          进入本期审片室 ${ICONS.chevronRight}
        </button>
      </div>
    </div>
  </article>`;
}

function renderWallCard(item: CatalogIssueSummary, idx: number): string {
  const badge = getStatusBadge(item.status);
  return `<article class="wall-poster-card corners" data-grid-card="${idx}" data-issue-card="${esc(item.id)}">
    <button class="wall-poster-btn" type="button" data-action="open-issue" data-issue="${esc(item.id)}" data-phase="script">
      <div class="wall-poster-frame">
        ${
          item.posterThumbUrl || item.posterUrl
            ? `<img src="${esc(item.posterThumbUrl || item.posterUrl)}" alt="《${esc(item.title)}》" loading="lazy" decoding="async" />`
            : `<div class="poster-placeholder"><span class="cond">NO.${esc(item.issueNumber)}</span><strong>《${esc(item.title)}》</strong></div>`
        }
        <span class="poster-issue-tag cond">NO.${esc(item.issueNumber)}</span>
        <span class="wall-status status-pill tone-${badge.tone}">${badge.code}</span>
      </div>
      <div class="wall-poster-meta">
        <div class="wall-title-row">
          <h3>《${esc(item.title)}》</h3>
          <span class="mono muted">${esc(item.date)}</span>
        </div>
        ${item.englishTitle ? `<div class="wall-en mono">${esc(item.englishTitle)}</div>` : ""}
        <div class="wall-specs mono">
          <span>${esc(item.durationTarget)}</span>
          <span>${esc(item.aspect)} · ${item.fps}FPS</span>
          <span>${item.counts.shots} SHOTS</span>
        </div>
        <div class="wall-lut">${item.palette
          .map(
            (c) =>
              `<span style="background:${esc(c.hex)}" title="${esc(c.name)}"></span>`,
          )
          .join("")}</div>
      </div>
    </button>
  </article>`;
}

export function renderLobbyContent(vm: ScreeningRoomViewModel): string {
  const issues = vm.catalog?.issues ?? [];
  const visible = filterIssues(vm, issues);

  const toolbarHtml = `<div class="stage-toolbar lobby-bar">
    <div class="tool-group">
      <span class="cond tool-title">REPERTOIRE ARCHIVE // 剧目期数总览 (${visible.length}/${issues.length} 期)</span>
      <div class="seg-group" role="tablist" aria-label="状态筛选">
        ${(
          [
            ["all", `全部期数 (${issues.length})`],
            ["mastered", "母版已成片"],
            ["in_progress", "制作中"],
          ] as const
        )
          .map(
            ([k, lbl]) =>
              `<button class="seg-btn${vm.lobbyFilter === k ? " active" : ""}" type="button" data-action="lobby-filter" data-val="${k}">${lbl}</button>`,
          )
          .join("")}
      </div>
    </div>
    <div class="tool-group">
      <input class="lobby-search" id="lobbySearchInput" type="search" value="${esc(vm.lobbyQuery)}" placeholder="搜索片名、期号、标签或模型..." aria-label="搜索剧目" />
      <div class="seg-group" role="tablist" aria-label="大厅视图">
        <button class="seg-btn${vm.lobbyLayout === "showcase" ? " active" : ""}" type="button" data-action="lobby-layout" data-val="showcase">${ICONS.console} 剧目展映</button>
        <button class="seg-btn${vm.lobbyLayout === "wall" ? " active" : ""}" type="button" data-action="lobby-layout" data-val="wall">${ICONS.grid} 海报墙</button>
      </div>
    </div>
  </div>`;

  if (visible.length === 0) {
    return `<div class="lobby-flow reveal">${toolbarHtml}<div class="empty-panel">当前片库或筛选条件下暂无剧目。请在片库目录下放入包含 <code>project.json</code> 的独立期数文件夹。</div></div>`;
  }

  const bodyHtml =
    vm.lobbyLayout === "wall"
      ? `<div class="poster-wall-grid" data-grid-nav="true">${visible.map((item, idx) => renderWallCard(item, idx)).join("")}</div>`
      : `<div class="showcase-stack">${visible.map(renderShowcaseCard).join("")}</div>`;

  return `<div class="lobby-flow reveal">${toolbarHtml}${bodyHtml}</div>`;
}
