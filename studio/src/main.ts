import "./styles/tokens.css";
import "./styles/layout.css";
import "./styles/components.css";
import "./styles/lobby.css";

import {
  getDecisionOption,
  isPhaseKey,
  PHASE_MAP,
  type PhaseKey,
} from "./model/phases";
import { renderDailiesSlateInner } from "./view/dailiesView";
import { fmtTimecode, ICONS } from "./view/html";
import { renderLobbyContent } from "./view/lobbyView";
import { renderLookdevInspectorInner } from "./view/lookdevView";
import {
  renderActiveStage,
  renderAppShell,
  renderConduitItems,
  renderKbdHint,
  renderSyncBadge,
} from "./view/shell";
import {
  ScreeningRoomViewModel,
  type ChangeReason,
} from "./viewmodel/screeningRoomVM";

const vm = new ScreeningRoomViewModel();
const root = document.getElementById("app")!;

function bindStageMediaEvents(): void {
  if (vm.route !== "film") return;

  if (vm.activePhase === "dailies" && vm.dailiesLayout === "console") {
    const player = document.getElementById(
      "dailiesPlayer",
    ) as HTMLVideoElement | null;
    if (!player) return;
    player.addEventListener("timeupdate", () => {
      const tc = document.getElementById("dailiesTC");
      if (tc) tc.textContent = fmtTimecode(player.currentTime);
    });
    player.addEventListener("ended", () => {
      const playable = vm.getPlayableShots();
      if (vm.selectedDailiesIdx + 1 < playable.length) {
        vm.selectDailies(vm.selectedDailiesIdx + 1, true);
      }
    });
    if (vm.dailiesAutoplayPending) {
      vm.dailiesAutoplayPending = false;
      void player.play().catch(() => {});
    }
  }

  if (vm.activePhase === "mixing" || vm.activePhase === "mastering") {
    const mv = document.getElementById(
      "masterVideo",
    ) as HTMLVideoElement | null;
    if (mv) {
      mv.addEventListener("timeupdate", () => {
        const tc = document.getElementById("masterTC");
        if (tc) tc.textContent = fmtTimecode(mv.currentTime);
      });
    }
    const stems = [
      ...document.querySelectorAll<HTMLAudioElement>("audio[data-stem-audio]"),
    ];
    for (const au of stems) {
      au.addEventListener("play", () => {
        if (mv && !mv.paused) mv.pause();
        for (const other of stems) {
          if (other !== au && !other.paused) other.pause();
        }
        for (const card of document.querySelectorAll<HTMLElement>(
          "[data-stem-card]",
        )) {
          card.classList.toggle(
            "playing",
            card.dataset.stemCard === au.dataset.stemAudio,
          );
        }
      });
      au.addEventListener("pause", () => {
        const id = au.dataset.stemAudio ?? "";
        const card = document.querySelector<HTMLElement>(
          `[data-stem-card="${CSS.escape(id)}"]`,
        );
        card?.classList.remove("playing");
      });
    }
  }
}

function patchChrome(): void {
  const def = PHASE_MAP[vm.activePhase];
  const prog = vm.getPhaseProgress(vm.activePhase);
  const idxEl = document.getElementById("headerIndex");
  const titleEl = document.getElementById("headerStageTitle");
  const codeEl = document.getElementById("headerStageCode");
  const subEl = document.getElementById("headerStageSub");
  const progEl = document.getElementById("teleProgress");
  const conduitEl = document.getElementById("conduitNav");
  const kbdEl = document.getElementById("kbdHint");

  if (idxEl) idxEl.textContent = def.index;
  if (titleEl) titleEl.textContent = def.title;
  if (codeEl) codeEl.textContent = def.code;
  if (subEl) subEl.textContent = def.subtitle;
  if (progEl) progEl.innerHTML = `SIGN-OFF: <b>${prog.done}/${prog.total}</b>`;
  if (conduitEl) conduitEl.innerHTML = renderConduitItems(vm);
  if (kbdEl) kbdEl.innerHTML = renderKbdHint(vm.activePhase);

  const prev = vm.getAdjacentPhase(-1);
  const next = vm.getAdjacentPhase(1);
  const prevBtn = document.getElementById(
    "prevPhaseBtn",
  ) as HTMLButtonElement | null;
  const nextBtn = document.getElementById(
    "nextPhaseBtn",
  ) as HTMLButtonElement | null;
  const prevLbl = document.getElementById("prevPhaseLbl");
  const nextLbl = document.getElementById("nextPhaseLbl");

  if (prevBtn) prevBtn.disabled = !prev;
  if (nextBtn) nextBtn.disabled = !next;
  if (prevLbl)
    prevLbl.textContent = prev
      ? `返回：${PHASE_MAP[prev].index} ${PHASE_MAP[prev].shortLabel}`
      : "已是首道工序";
  if (nextLbl)
    nextLbl.textContent = next
      ? `推进至：${PHASE_MAP[next].index} ${PHASE_MAP[next].shortLabel}`
      : "已达终审母版";

  const noteBtn = document.getElementById("directorNoteBtn");
  const hasNote = Boolean(vm.getPhaseState(vm.activePhase).directorNote.trim());
  noteBtn?.classList.toggle("has-dot", hasNote);
  const drawer = document.getElementById("directorDrawer");
  drawer?.classList.toggle("open", vm.directorNoteOpen);
  const noteInput = document.getElementById(
    "directorNoteInput",
  ) as HTMLTextAreaElement | null;
  if (noteInput && document.activeElement !== noteInput) {
    noteInput.value = vm.getPhaseState(vm.activePhase).directorNote;
  }
}

function patchReviewStates(): void {
  const phase = vm.activePhase;
  const prog = vm.getPhaseProgress(phase);
  const progEl = document.getElementById("teleProgress");
  if (progEl) progEl.innerHTML = `SIGN-OFF: <b>${prog.done}/${prog.total}</b>`;
  const conduitEl = document.getElementById("conduitNav");
  if (conduitEl) conduitEl.innerHTML = renderConduitItems(vm);

  for (const card of document.querySelectorAll<HTMLElement>("[data-card]")) {
    const id = card.dataset.card ?? "";
    card.dataset.decision = vm.getDecision(id, phase);
  }

  for (const btn of document.querySelectorAll<HTMLButtonElement>(
    '[data-action="decide"]',
  )) {
    const id = btn.dataset.id ?? "";
    const p = (
      btn.dataset.phase && isPhaseKey(btn.dataset.phase)
        ? btn.dataset.phase
        : phase
    ) as PhaseKey;
    btn.classList.toggle("active", vm.getDecision(id, p) === btn.dataset.val);
  }

  for (const badge of document.querySelectorAll<HTMLElement>(
    "[data-rail-st]",
  )) {
    const id = badge.dataset.railSt ?? "";
    const opt = getDecisionOption(phase, vm.getDecision(id, phase));
    badge.className = `rail-badge mono${opt ? ` tone-${opt.tone}` : ""}`;
    badge.textContent = opt ? opt.code : "待审";
  }

  for (const cell of document.querySelectorAll<HTMLElement>("[data-fs-id]")) {
    const id = cell.dataset.fsId ?? "";
    const opt = getDecisionOption("dailies", vm.getDecision(id, "dailies"));
    cell.dataset.tone = opt?.tone ?? "";
  }

  const noteBtn = document.getElementById("directorNoteBtn");
  noteBtn?.classList.toggle(
    "has-dot",
    Boolean(vm.getPhaseState(phase).directorNote.trim()),
  );
}

function patchSelection(): void {
  if (vm.activePhase === "lookdev" && vm.lookdevLayout === "console") {
    const assets = vm.envelope?.project.assets ?? [];
    const active = assets[vm.selectedLookdevIdx];
    if (!active) return;

    const code = document.getElementById("lookdevHeroCode");
    const role = document.getElementById("lookdevHeroRole");
    const img = document.getElementById(
      "lookdevHeroImg",
    ) as HTMLImageElement | null;
    const zoomBtn = document.getElementById("lookdevZoomBtn");
    const inspector = document.getElementById("lookdevInspector");

    if (code) code.textContent = active.id;
    if (role) role.textContent = active.role || "";
    if (img) {
      img.src = active.src || "";
      img.alt = active.id;
      img.dataset.src = active.src || "";
      img.dataset.cap = `${active.id} · ${active.role || ""}`;
      img.dataset.meta = active.model || "";
    }
    if (zoomBtn) {
      zoomBtn.dataset.src = active.src || "";
      zoomBtn.dataset.cap = `${active.id} · ${active.role || ""}`;
      zoomBtn.dataset.meta = active.model || "";
    }
    if (inspector) {
      inspector.innerHTML = renderLookdevInspectorInner(vm, active);
    }
    for (const item of document.querySelectorAll<HTMLElement>(
      "#lookdevRail .rail-item",
    )) {
      const idx = Number(item.dataset.idx);
      const isAct = idx === vm.selectedLookdevIdx;
      item.classList.toggle("active", isAct);
      if (isAct) item.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    const counter = document.querySelector(".pane-rail .pane-head code");
    if (counter)
      counter.textContent = `${vm.selectedLookdevIdx + 1}/${assets.length}`;
    return;
  }

  if (vm.activePhase === "dailies" && vm.dailiesLayout === "console") {
    const playable = vm.getPlayableShots();
    const active = playable[vm.selectedDailiesIdx];
    if (!active) return;

    const code = document.getElementById("dailiesCode");
    const scene = document.getElementById("dailiesScene");
    const tc = document.getElementById("dailiesTC");
    const player = document.getElementById(
      "dailiesPlayer",
    ) as HTMLVideoElement | null;
    const inspector = document.getElementById("dailiesInspector");

    if (code) code.textContent = active.id;
    if (scene) scene.textContent = active.scene || "";
    if (tc) tc.textContent = "00:00:00:00";
    if (player) {
      const nextSrc = active.hd_src || active.clip_src || "";
      if (player.getAttribute("src") !== nextSrc) {
        player.src = nextSrc;
      } else {
        player.currentTime = 0;
      }
      if (vm.dailiesAutoplayPending) {
        vm.dailiesAutoplayPending = false;
        void player.play().catch(() => {});
      }
    }
    if (inspector) {
      inspector.innerHTML = renderDailiesSlateInner(vm, active);
    }
    for (const item of document.querySelectorAll<HTMLElement>(
      "#dailiesRail .rail-item",
    )) {
      const idx = Number(item.dataset.idx);
      const isAct = idx === vm.selectedDailiesIdx;
      item.classList.toggle("active", isAct);
      if (isAct) item.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    for (const cell of document.querySelectorAll<HTMLElement>(
      "#dailiesFilmstrip .fs-cell",
    )) {
      cell.classList.toggle(
        "active",
        Number(cell.dataset.idx) === vm.selectedDailiesIdx,
      );
    }
    const counter = document.querySelector(".pane-rail .pane-head code");
    if (counter)
      counter.textContent = `${vm.selectedDailiesIdx + 1}/${playable.length}`;
  }
}

function patchSyncAndToast(): void {
  const syncEl = document.getElementById("teleSync");
  if (syncEl) syncEl.innerHTML = renderSyncBadge(vm);
  const toastEl = document.getElementById("toast");
  if (toastEl) {
    toastEl.textContent = vm.toast?.message || "";
    toastEl.className = `toast${vm.toast ? ` show tone-${vm.toast.tone}` : ""}`;
  }
}

function patchLightbox(): void {
  const lb = document.getElementById("lightbox");
  const img = document.getElementById("lbImg") as HTMLImageElement | null;
  const cap = document.getElementById("lbCap");
  const meta = document.getElementById("lbMeta");
  if (!lb) return;
  lb.classList.toggle("open", Boolean(vm.lightbox));
  if (vm.lightbox) {
    if (img) {
      img.src = vm.lightbox.src;
      img.alt = vm.lightbox.caption;
    }
    if (cap) cap.textContent = vm.lightbox.caption;
    if (meta) meta.textContent = vm.lightbox.meta || "";
  }
}

function render(reason: ChangeReason): void {
  if (reason === "review") {
    patchReviewStates();
    return;
  }
  if (reason === "selection") {
    patchSelection();
    return;
  }
  if (reason === "guide") {
    for (const g of document.querySelectorAll<HTMLElement>(
      "[data-optical-guide]",
    )) {
      g.classList.toggle("on", vm.opticalGuideOn);
    }
    for (const b of document.querySelectorAll<HTMLElement>(
      '[data-action="toggle-guide"]',
    )) {
      b.classList.toggle("active", vm.opticalGuideOn);
    }
    return;
  }
  if (reason === "lightbox") {
    patchLightbox();
    return;
  }
  if (reason === "theme") {
    const btn = document.getElementById("themeToggleBtn");
    if (btn)
      btn.innerHTML = `${ICONS.sunMoon} ${vm.theme === "dark" ? "暗房模式" : "工程蓝图"}`;
    return;
  }
  if (reason === "sync") {
    if (!document.getElementById("stageRoot") && vm.syncState === "error") {
      root.innerHTML = renderAppShell(vm);
      return;
    }
    patchSyncAndToast();
    return;
  }

  if (reason === "layout" && vm.route === "lobby") {
    const stageRoot = document.getElementById("stageRoot");
    if (stageRoot) {
      const searchFocused = document.activeElement?.id === "lobbySearchInput";
      const selStart =
        (document.activeElement as HTMLInputElement | null)?.selectionStart ??
        null;
      stageRoot.innerHTML = renderLobbyContent(vm);
      if (searchFocused) {
        const nextSearch = document.getElementById(
          "lobbySearchInput",
        ) as HTMLInputElement | null;
        if (nextSearch) {
          nextSearch.focus();
          if (selStart !== null)
            nextSearch.setSelectionRange(selStart, selStart);
        }
      }
      return;
    }
  }

  if ((reason === "phase" || reason === "layout") && vm.route === "film") {
    const stageRoot = document.getElementById("stageRoot");
    if (stageRoot && vm.envelope) {
      patchChrome();
      stageRoot.innerHTML = renderActiveStage(vm);
      bindStageMediaEvents();
      window.scrollTo({ top: 0, behavior: "instant" });
      return;
    }
  }

  root.innerHTML = renderAppShell(vm);
  bindStageMediaEvents();
  if (reason === "route") {
    window.scrollTo({ top: 0, behavior: "instant" });
  }
}

// Delegated clicks
root.addEventListener("click", (ev) => {
  const target = (ev.target as HTMLElement | null)?.closest<HTMLElement>(
    "[data-action]",
  );
  if (!target) {
    if ((ev.target as HTMLElement | null)?.id === "lightbox") {
      vm.closeLightbox();
    }
    return;
  }

  const action = target.dataset.action;
  switch (action) {
    case "open-issue": {
      const issue = target.dataset.issue ?? "";
      const rawPhase = target.dataset.phase ?? "script";
      const phase: PhaseKey = isPhaseKey(rawPhase) ? rawPhase : "script";
      if (issue) void vm.openIssue(issue, phase);
      break;
    }
    case "go-lobby":
      vm.goLobby();
      break;
    case "lobby-layout":
      vm.setLobbyLayout(target.dataset.val === "wall" ? "wall" : "showcase");
      break;
    case "lobby-filter": {
      const val = target.dataset.val;
      if (val === "all" || val === "mastered" || val === "in_progress") {
        vm.setLobbyFilter(val);
      }
      break;
    }
    case "set-phase": {
      const p = target.dataset.phase ?? "";
      if (isPhaseKey(p)) vm.setPhase(p);
      break;
    }
    case "step-phase": {
      const d = Number(target.dataset.delta) < 0 ? -1 : 1;
      vm.stepPhase(d);
      break;
    }
    case "toggle-theme":
      vm.toggleTheme();
      break;
    case "refresh":
      void vm.refreshAll(true);
      break;
    case "toggle-guide":
      vm.toggleOpticalGuide();
      break;
    case "toggle-director-note":
      vm.toggleDirectorNoteDrawer();
      break;
    case "script-layout":
      vm.setScriptLayout(target.dataset.val === "sheet" ? "sheet" : "grid");
      break;
    case "script-filter": {
      const val = target.dataset.val;
      if (
        val === "all" ||
        val === "pending" ||
        val === "approved" ||
        val === "flagged"
      ) {
        vm.setScriptFilter(val);
      }
      break;
    }
    case "lookdev-layout":
      vm.setLookdevLayout(target.dataset.val === "wall" ? "wall" : "console");
      break;
    case "dailies-layout":
      vm.setDailiesLayout(target.dataset.val === "wall" ? "wall" : "console");
      break;
    case "select-lookdev":
      vm.selectLookdev(Number(target.dataset.idx));
      break;
    case "step-lookdev":
      vm.selectLookdev(
        vm.selectedLookdevIdx + (Number(target.dataset.delta) || 1),
      );
      break;
    case "select-dailies":
      vm.selectDailies(Number(target.dataset.idx), true);
      break;
    case "step-dailies":
      vm.selectDailies(
        vm.selectedDailiesIdx + (Number(target.dataset.delta) || 1),
        true,
      );
      break;
    case "play-reel":
      vm.selectDailies(0, true);
      break;
    case "decide": {
      const id = target.dataset.id ?? "";
      const val = target.dataset.val ?? "";
      const p =
        target.dataset.phase && isPhaseKey(target.dataset.phase)
          ? target.dataset.phase
          : vm.activePhase;
      if (id && val) vm.setDecision(id, val, p);
      break;
    }
    case "approve-remaining":
      vm.approveRemaining();
      break;
    case "copy-phase":
      void vm.copyPhaseNotes();
      break;
    case "copy-full":
      void vm.copyFullNotes();
      break;
    case "lightbox": {
      const src = target.dataset.src ?? "";
      if (src) {
        vm.openLightbox({
          src,
          caption: target.dataset.cap ?? "",
          meta: target.dataset.meta ?? "",
        });
      }
      break;
    }
    case "close-lightbox":
      vm.closeLightbox();
      break;
  }
});

// Delegated inputs
root.addEventListener("input", (ev) => {
  const el = ev.target as HTMLInputElement | HTMLTextAreaElement | null;
  if (!el) return;
  if (el.id === "lobbySearchInput") {
    vm.setLobbyQuery(el.value);
    return;
  }
  if (el.id === "directorNoteInput") {
    vm.setDirectorNote(el.value);
    return;
  }
  if (el.dataset.note) {
    vm.setNote(el.dataset.note, el.value);
    return;
  }
  if (el.dataset.edit && el.dataset.field) {
    vm.setFieldEdit(el.dataset.edit, el.dataset.field, el.value);
  }
});

// Keyboard shortcuts
window.addEventListener("keydown", (ev) => {
  if (ev.key === "Escape" && vm.lightbox) {
    vm.closeLightbox();
    return;
  }
  if (vm.route !== "film") return;
  const active = document.activeElement;
  if (active && (active.tagName === "INPUT" || active.tagName === "TEXTAREA"))
    return;

  if (ev.key.toLowerCase() === "g") {
    vm.toggleOpticalGuide();
    return;
  }

  if (vm.activePhase === "lookdev" && vm.lookdevLayout === "console") {
    const assets = vm.envelope?.project.assets ?? [];
    if (ev.key === "ArrowRight") vm.selectLookdev(vm.selectedLookdevIdx + 1);
    else if (ev.key === "ArrowLeft")
      vm.selectLookdev(vm.selectedLookdevIdx - 1);
    else if (ev.key.toLowerCase() === "f") {
      const cur = assets[vm.selectedLookdevIdx];
      if (cur?.src)
        vm.openLightbox({
          src: cur.src,
          caption: `${cur.id} · ${cur.role || ""}`,
          meta: cur.model,
        });
    } else if (["1", "2", "3", "4"].includes(ev.key)) {
      const opt = PHASE_MAP.lookdev.decisions[Number(ev.key) - 1];
      const cur = assets[vm.selectedLookdevIdx];
      if (opt && cur) vm.setDecision(cur.id, opt.value, "lookdev");
    }
    return;
  }

  if (vm.activePhase === "dailies" && vm.dailiesLayout === "console") {
    const player = document.getElementById(
      "dailiesPlayer",
    ) as HTMLVideoElement | null;
    const playable = vm.getPlayableShots();
    if (ev.key === " " && player) {
      ev.preventDefault();
      if (player.paused) void player.play().catch(() => {});
      else player.pause();
    } else if (ev.key === "ArrowRight") {
      vm.selectDailies(vm.selectedDailiesIdx + 1, true);
    } else if (ev.key === "ArrowLeft") {
      vm.selectDailies(vm.selectedDailiesIdx - 1, true);
    } else if (["1", "2", "3", "4"].includes(ev.key)) {
      const opt = PHASE_MAP.dailies.decisions[Number(ev.key) - 1];
      const cur = playable[vm.selectedDailiesIdx];
      if (opt && cur) vm.setDecision(cur.id, opt.value, "dailies");
    }
    return;
  }

  if (
    (vm.activePhase === "mixing" || vm.activePhase === "mastering") &&
    ev.key === " "
  ) {
    const mv = document.getElementById(
      "masterVideo",
    ) as HTMLVideoElement | null;
    if (mv) {
      ev.preventDefault();
      if (mv.paused) void mv.play().catch(() => {});
      else mv.pause();
    }
  }
});

vm.subscribe(render);
void vm.init();
