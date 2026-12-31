import { PHASE_MAP, PHASES } from "../model/phases";
import type { ScreeningRoomViewModel } from "../viewmodel/screeningRoomVM";
import { renderCastingView } from "./castingView";
import { renderDailiesView } from "./dailiesView";
import { esc, ICONS } from "./html";
import { renderLobbyContent } from "./lobbyView";
import { renderLookdevView } from "./lookdevView";
import { renderMasteringView } from "./masteringView";
import { renderMixingView } from "./mixingView";
import { renderScriptView } from "./scriptView";

export function renderConduitItems(vm: ScreeningRoomViewModel): string {
  const availability = vm.envelope?.availability;
  return PHASES.map((phase) => {
    const avail = availability ? availability[phase.key] : true;
    const isActive = vm.activePhase === phase.key;
    const prog = vm.getPhaseProgress(phase.key);
    const isDone = prog.total > 0 && prog.done >= prog.total && !isActive;
    const cls = [
      "conduit-step",
      isActive ? "active" : "",
      !avail ? "locked" : "",
      isDone ? "done" : "",
    ]
      .filter(Boolean)
      .join(" ");
    const badge = !avail
      ? phase.key === "casting"
        ? "免配"
        : "待建"
      : prog.done > 0
        ? `${prog.done}/${prog.total}`
        : isActive
          ? "LIVE"
          : `${prog.total}`;
    return `<button class="${cls}" type="button" data-action="set-phase" data-phase="${phase.key}" ${!avail ? "disabled" : ""} title="${esc(phase.title)}">
      <span class="conduit-num">${phase.index}</span>
      <span class="conduit-lbl">${esc(phase.shortLabel)}</span>
      <span class="conduit-badge mono">${badge}</span>
    </button>`;
  }).join("");
}

export function renderSyncBadge(vm: ScreeningRoomViewModel): string {
  if (vm.syncState === "loading") {
    return `<span class="live-dot pulse"></span><b>LOADING</b>`;
  }
  if (vm.syncState === "error") {
    return `<span class="live-dot err"></span><b>DISCONNECTED</b>`;
  }
  if (vm.syncState === "updated") {
    return `<span class="live-dot ok"></span><b><span class="hide-sm">LIVE SYNC · </span>已热更新</b>`;
  }
  const modeTag = import.meta.hot ? "LIVE" : "ONLINE";
  return `<span class="live-dot"></span><b><span class="hide-sm">CINEMIST STUDIO · </span>${modeTag}</b>`;
}

export function renderKbdHint(vm: ScreeningRoomViewModel): string {
  const phase = vm.activePhase;
  if (phase === "script") {
    if (vm.scriptLayout === "console") {
      return `<span class="kbd">↑</span><span class="kbd">↓</span> 切镜 · <span class="kbd">←</span><span class="kbd">→</span> 切工序 · <span class="kbd">G</span> 辅助线 · <span class="kbd">F</span> 灯箱 · <span class="kbd">1-4</span> 签核`;
    }
    if (vm.scriptLayout === "wall") {
      return `<span class="kbd">↑</span><span class="kbd">↓</span><span class="kbd">←</span><span class="kbd">→</span> 网格移动焦点 · <span class="kbd">Enter</span> 灯箱 · <span class="kbd">1-4</span> 签核 · <span class="kbd">[</span><span class="kbd">]</span> 切工序`;
    }
    return `直接点击单元格改写分镜 · <span class="kbd">[</span><span class="kbd">]</span> 切换制片工序`;
  }
  if (phase === "lookdev") {
    if (vm.lookdevLayout === "wall") {
      return `<span class="kbd">↑</span><span class="kbd">↓</span><span class="kbd">←</span><span class="kbd">→</span> 网格移动焦点 · <span class="kbd">Enter</span> 灯箱 · <span class="kbd">1-4</span> 签核 · <span class="kbd">[</span><span class="kbd">]</span> 切工序`;
    }
    return `<span class="kbd">↑</span><span class="kbd">↓</span> 切图 · <span class="kbd">←</span><span class="kbd">→</span> 切工序 · <span class="kbd">G</span> 辅助线 · <span class="kbd">F</span> 灯箱 · <span class="kbd">1-4</span> 签核`;
  }
  if (phase === "casting") {
    if (vm.castingLayout === "wall") {
      return `<span class="kbd">↑</span><span class="kbd">↓</span><span class="kbd">←</span><span class="kbd">→</span> 网格移动焦点 · <span class="kbd">Enter</span> 试听 · <span class="kbd">1-4</span> 定角 · <span class="kbd">[</span><span class="kbd">]</span> 切工序`;
    }
    return `<span class="kbd">↑</span><span class="kbd">↓</span> 切角色 · <span class="kbd">←</span><span class="kbd">→</span> 切工序 · <span class="kbd">Space</span> 试听播停 · <span class="kbd">1-4</span> 定角`;
  }
  if (phase === "dailies") {
    if (vm.dailiesLayout === "wall") {
      return `<span class="kbd">↑</span><span class="kbd">↓</span><span class="kbd">←</span><span class="kbd">→</span> 网格移动焦点 · <span class="kbd">Enter</span> 播停 · <span class="kbd">1-4</span> 签核 · <span class="kbd">[</span><span class="kbd">]</span> 切工序`;
    }
    return `<span class="kbd">↑</span><span class="kbd">↓</span> 切镜 · <span class="kbd">←</span><span class="kbd">→</span> 步进1s(Shift逐帧) · <span class="kbd">Space</span> 播停 · <span class="kbd">[</span><span class="kbd">]</span> 切工序 · <span class="kbd">1-4</span> 签核`;
  }
  return `<span class="kbd">←</span><span class="kbd">→</span> 步进1s(Shift逐帧) · <span class="kbd">Space</span> 播停 · <span class="kbd">[</span><span class="kbd">]</span> 切工序 · <span class="kbd">G</span> 辅助线`;
}

export function renderActiveStage(vm: ScreeningRoomViewModel): string {
  switch (vm.activePhase) {
    case "script":
      return renderScriptView(vm);
    case "lookdev":
      return renderLookdevView(vm);
    case "casting":
      return renderCastingView(vm);
    case "dailies":
      return renderDailiesView(vm);
    case "mixing":
      return renderMixingView(vm);
    case "mastering":
      return renderMasteringView(vm);
  }
}

function renderSharedOverlays(vm: ScreeningRoomViewModel): string {
  const multi = vm.lightboxGallery.length > 1;
  return `<div class="lightbox${vm.lightbox ? " open" : ""}" id="lightbox" role="dialog" aria-modal="true" aria-label="全屏光学灯箱">
    <div class="lightbox-frame corners">
      <img id="lbImg" src="${esc(vm.lightbox?.src || "")}" alt="${esc(vm.lightbox?.caption || "")}" />
    </div>
    <div class="lightbox-bar mono">
      <button class="btn btn-ghost" id="lbPrev" type="button" data-action="step-lightbox" data-delta="-1"${multi ? "" : " hidden"}>${ICONS.chevronLeft} ←</button>
      <span id="lbCap">${esc(vm.lightbox?.caption || "")}</span>
      <span class="muted" id="lbMeta">${esc(vm.lightbox?.meta || "")}</span>
      <button class="btn btn-ghost" id="lbNext" type="button" data-action="step-lightbox" data-delta="1"${multi ? "" : " hidden"}>→ ${ICONS.chevronRight}</button>
      <button class="btn btn-ghost" type="button" data-action="close-lightbox">ESC 关闭灯箱</button>
    </div>
  </div>
  <div class="toast${vm.toast ? ` show tone-${vm.toast.tone}` : ""}" id="toast" role="status" aria-live="polite">${esc(vm.toast?.message || "")}</div>`;
}

export function renderAppShell(vm: ScreeningRoomViewModel): string {
  if (vm.syncState === "error" && !vm.catalog && !vm.envelope) {
    return `<div class="fatal-shell">
      <div class="fatal-box corners">
        <div class="cell-head"><span>CINEMIST 烟影 // CONNECTION ERROR</span><code class="mono">API/CATALOG</code></div>
        <h1>无法连接片库服务</h1>
        <p class="mono muted">${esc(vm.errorMessage)}</p>
        <button class="btn btn-signal" type="button" data-action="refresh">${ICONS.refresh} 重新连接片库</button>
      </div>
    </div>`;
  }

  if (!vm.catalog) {
    return `<div class="fatal-shell">
      <div class="fatal-box">
        <div class="cell-head"><span>CINEMIST 烟影 // STUDIO</span><code class="mono">BOOTING</code></div>
        <p class="mono muted">正在扫描片库与每期独立 project.json 清单...</p>
      </div>
    </div>`;
  }

  // =========================================================================
  // ROUTE A: MULTI-ISSUE CINEMA LOBBY (剧目放映厅)
  // =========================================================================
  if (vm.route === "lobby" || !vm.envelope) {
    const issueCount = vm.catalog.issues.length;
    const masteredCount = vm.catalog.issues.filter(
      (i) => i.status === "mastered",
    ).length;
    return `<header class="console-top">
      <div class="telemetry-strip mono">
        <div class="tele-group">
          <span class="tele-item" id="teleSync">${renderSyncBadge(vm)}</span>
          <span class="tele-sep hide-sm"></span>
          <span class="tele-item hide-sm">LIBRARY: <b>${esc(vm.catalog.libraryName)}</b></span>
          <span class="tele-item hide-md">ISSUES: <b>${issueCount}</b> · MASTERED: <b>${masteredCount}</b></span>
          <span class="tele-item hide-lg">SCHEMA: <b>JSON-DRIVEN ISOLATED ASSETS</b></span>
        </div>
        <div class="tele-group">
          <button class="tele-btn" type="button" data-action="refresh" title="重新扫描片库目录与所有期数 project.json">${ICONS.refresh} 刷新片库</button>
          <button class="tele-btn" id="themeToggleBtn" type="button" data-action="toggle-theme">${ICONS.sunMoon} ${vm.theme === "dark" ? "暗房模式" : "工程蓝图"}</button>
        </div>
      </div>

      <div class="nav-bar">
        <div class="brand-block">
          <div class="brand-logo-box corners">
            <picture>
              <source srcset="/logo.webp" type="image/webp" />
              <img class="brand-logo-img" src="/logo.png" alt="Cinemist 烟影" width="44" height="44" decoding="async" />
            </picture>
          </div>
          <div class="brand-text">
            <div class="film-title-row brand-title-row">
              <h1 class="film-title brand-wordmark">
                <span class="brand-en">Cinemist</span>
                <span class="brand-cn">烟影</span>
              </h1>
              <span class="brand-etymology mono">Cine（电影）+ Mist（山岚雾气）</span>
              <span class="stage-code mono hide-lg">REPERTOIRE HALL // 剧目放映厅</span>
            </div>
            <div class="stage-sub">剧目放映厅 · 多期 AI 电影短片审片与母版档案库 · 点击院线海报进入全流程 DI 审片室</div>
          </div>
        </div>
      </div>
    </header>

    <main class="lobby-root" id="stageRoot">${renderLobbyContent(vm)}</main>
    ${renderSharedOverlays(vm)}`;
  }

  // =========================================================================
  // ROUTE B: PER-ISSUE 5-PHASE DI SCREENING ROOM
  // =========================================================================
  const { project, projectDirName } = vm.envelope;
  const def = PHASE_MAP[vm.activePhase];
  const prog = vm.getPhaseProgress(vm.activePhase);
  const prevPhase = vm.getAdjacentPhase(-1);
  const nextPhase = vm.getAdjacentPhase(1);
  const issueNo = project.issue?.number || "01";
  const issueDate = project.issue?.date || "";
  const modelText = Object.values(project.models ?? {})
    .filter(Boolean)
    .map((m) => String(m).replace(/\s*\([^)]*\)/g, ""))
    .join(" · ");
  const hasDirNote = Boolean(
    vm.getPhaseState(vm.activePhase).directorNote.trim(),
  );
  const swatches = (project.palette ?? [])
    .map(
      (c) =>
        `<span class="tele-swatch" style="background:${esc(c.hex)}" title="${esc(c.name)} ${esc(c.hex)}"></span>`,
    )
    .join("");

  return `<header class="console-top">
    <div class="telemetry-strip mono">
      <div class="tele-group">
        <button class="tele-btn lobby-back-btn" type="button" data-action="go-lobby" title="返回 Cinemist（烟影）剧目放映厅">${ICONS.chevronLeft}<img class="tele-logo" src="/logo.webp" alt="" width="15" height="15" /><span>Cinemist 烟影</span><span class="tele-count">(${vm.catalog.issues.length})</span></button>
        <span class="tele-sep hide-sm"></span>
        <span class="tele-item hide-sm" id="teleSync">${renderSyncBadge(vm)}</span>
        <span class="tele-sep hide-md"></span>
        <span class="tele-item hide-md">ISSUE: <b>NO.${esc(issueNo)}${issueDate ? ` · ${esc(issueDate)}` : ""}</b> (${esc(projectDirName)})</span>
        <span class="tele-item hide-lg">FORMAT: <b>${esc(project.aspect || "16:9")} · ${project.fps || 24}.000 FPS · ${esc(project.duration_target || "—")}</b></span>
        ${swatches ? `<span class="tele-item hide-lg">${swatches}</span>` : ""}
      </div>
      <div class="tele-group">
        <span class="tele-item hide-sm" id="teleProgress">SIGN-OFF: <b>${prog.done}/${prog.total}</b></span>
        ${modelText ? `<span class="tele-item hide-xl" title="${esc(modelText)}">ENGINE: <b class="tele-trunc">${esc(modelText)}</b></span>` : ""}
        <button class="tele-btn" type="button" data-action="refresh" title="从磁盘重新读取本期 project.json 与最新素材">${ICONS.refresh} 刷新片源</button>
        <button class="tele-btn" id="themeToggleBtn" type="button" data-action="toggle-theme">${ICONS.sunMoon} ${vm.theme === "dark" ? "暗房模式" : "工程蓝图"}</button>
      </div>
    </div>

    <div class="nav-bar">
      <div class="brand-block">
        <div class="stage-index"><span id="headerIndex">${def.index}</span></div>
        <div class="brand-text">
          <div class="film-title-row">
            <h1 class="film-title">《${esc(project.title || "未命名影片")}》</h1>
            <span class="stage-title-text" id="headerStageTitle">${esc(def.title)}</span>
            <span class="stage-code mono hide-lg" id="headerStageCode">${esc(def.code)}</span>
          </div>
          <div class="stage-sub" id="headerStageSub">${esc(def.subtitle)}</div>
        </div>
      </div>
      <nav class="conduit" id="conduitNav" aria-label="影视制片审片工序">${renderConduitItems(vm)}</nav>
    </div>
  </header>

  <main class="stage-root" id="stageRoot">${renderActiveStage(vm)}</main>

  <section class="director-drawer${vm.directorNoteOpen ? " open" : ""}" id="directorDrawer" aria-label="导演审片总批注">
    <div class="drawer-inner">
      <div class="cell-head">
        <span>DIRECTOR'S SCREENING NOTES // ${esc(def.index)} ${esc(def.shortLabel)} · 导演审片总批注</span>
        <button class="btn-mini" type="button" data-action="toggle-director-note">收起</button>
      </div>
      <textarea class="note-box" id="directorNoteInput" rows="3" placeholder="记录本阶段的整体节奏、光色定调、混录平衡或放行推进指令...">${esc(vm.getPhaseState(vm.activePhase).directorNote)}</textarea>
    </div>
  </section>

  <footer class="console-dock">
    <div class="dock-left">
      <button class="btn" id="prevPhaseBtn" type="button" data-action="step-phase" data-delta="-1" ${prevPhase ? "" : "disabled"}>
        ${ICONS.chevronLeft}
        <span id="prevPhaseLbl">${prevPhase ? `返回：${PHASE_MAP[prevPhase].index} ${PHASE_MAP[prevPhase].shortLabel}` : "已是首道工序"}</span>
      </button>
      <span class="kbd-hint mono" id="kbdHint">${renderKbdHint(vm)}</span>
    </div>
    <div class="dock-right">
      <button class="btn btn-ghost${hasDirNote ? " has-dot" : ""}" id="directorNoteBtn" type="button" data-action="toggle-director-note">
        ${ICONS.note} 导演总批注
      </button>
      <button class="btn btn-ghost" type="button" data-action="approve-remaining">
        ${ICONS.check} 未审项批量签核
      </button>
      <button class="btn" type="button" data-action="copy-full">
        ${ICONS.copy} 导出全流程审片单
      </button>
      <button class="btn btn-signal" type="button" data-action="copy-phase">
        ${ICONS.exportDoc} 复制本阶段修改单
      </button>
      <button class="btn" id="nextPhaseBtn" type="button" data-action="step-phase" data-delta="1" ${nextPhase ? "" : "disabled"}>
        <span id="nextPhaseLbl">${nextPhase ? `推进至：${PHASE_MAP[nextPhase].index} ${PHASE_MAP[nextPhase].shortLabel}` : "已达终审母版"}</span>
        ${ICONS.chevronRight}
      </button>
    </div>
  </footer>

  ${renderSharedOverlays(vm)}`;
}
