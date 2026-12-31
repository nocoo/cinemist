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
import { renderCastingInspectorInner } from "./view/castingView";
import { renderDailiesSlateInner } from "./view/dailiesView";
import { esc, fmtTimecode, ICONS, renderOpticalGuide } from "./view/html";
import { renderLobbyContent } from "./view/lobbyView";
import { renderLookdevInspectorInner } from "./view/lookdevView";
import { renderScriptInspectorInner } from "./view/scriptView";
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
  type LightboxPayload,
} from "./viewmodel/screeningRoomVM";

const vm = new ScreeningRoomViewModel();
const root = document.getElementById("app")!;

function getStageLightboxGallery(): LightboxPayload[] {
  const project = vm.envelope?.project;
  if (!project) return [];
  if (vm.activePhase === "script") {
    return (project.shots ?? [])
      .filter((s) => Boolean(s.keyframe_src))
      .map((s) => ({
        src: s.keyframe_src!,
        caption: `${s.id} · ${s.scene || ""} (分镜关键帧)`,
        meta: `${s.shot_size || ""} · ${s.camera || ""}`.trim(),
      }));
  }
  if (vm.activePhase === "lookdev") {
    return (project.assets ?? [])
      .filter((a) => Boolean(a.src))
      .map((a) => ({
        src: a.src!,
        caption: `${a.id} · ${a.role || ""}`,
        meta: a.model || "",
      }));
  }
  return [];
}

function measureGridColumns(grid: HTMLElement): number {
  const cards = [...grid.querySelectorAll<HTMLElement>("[data-grid-card]")];
  if (cards.length <= 1) return 1;
  const firstTop = Math.round(cards[0].getBoundingClientRect().top);
  let cols = 0;
  for (const card of cards) {
    if (
      Math.abs(Math.round(card.getBoundingClientRect().top) - firstTop) <= 8
    ) {
      cols += 1;
    } else {
      break;
    }
  }
  return Math.max(1, cols);
}

function applyGridFocus(grid: HTMLElement, nextIdx: number): void {
  const cards = [...grid.querySelectorAll<HTMLElement>("[data-grid-card]")];
  if (cards.length === 0) return;
  const clamped = Math.max(0, Math.min(cards.length - 1, nextIdx));
  vm.focusedGridIdx = clamped;
  cards.forEach((card, i) => {
    card.classList.toggle("kbd-focus", i === clamped);
  });
  cards[clamped].scrollIntoView({ block: "nearest", behavior: "smooth" });
}

function seekVideo(
  player: HTMLVideoElement,
  deltaSec: number,
  tcElId: string,
): void {
  const dur = Number.isFinite(player.duration)
    ? player.duration
    : Number.POSITIVE_INFINITY;
  const next = Math.max(0, Math.min(dur, player.currentTime + deltaSec));
  player.currentTime = next;
  const tc = document.getElementById(tcElId);
  if (tc) tc.textContent = fmtTimecode(next);
}

function bindStageMediaEvents(): void {
  if (vm.route !== "film") return;

  if (vm.activePhase === "casting" && vm.castingLayout === "console") {
    const cast = vm.envelope?.project.cast ?? [];
    const active = cast[vm.selectedCastingIdx];
    if (!active) return;

    const code = document.getElementById("castingHeroCode");
    const ch = document.getElementById("castingHeroChar");
    const meta = document.getElementById("castingHeroMeta");
    const center = document.getElementById("castingCenter");
    const inspector = document.getElementById("castingInspector");

    if (code) code.textContent = active.id;
    if (ch) ch.textContent = active.character;
    if (meta) {
      meta.textContent = `${active.voice || ""} · ${active.model || "Gemini 3.8 Flash TTS"}`;
    }
    if (center) {
      const soundDesign = vm.envelope?.project.sound_design;
      center.innerHTML = `${
        active.avatar_src
          ? `<div class="casting-portrait-frame">
              <img src="${esc(active.avatar_src)}" alt="${esc(active.character)}" data-action="lightbox" data-src="${esc(active.avatar_src)}" data-cap="${esc(active.character)} · 定妆参考" />
            </div>`
          : ""
      }
      <div class="casting-audition-deck">
        <div class="cell-head"><span>AUDITION LINE // 试音样条台词</span><code class="mono">${active.polyphone_checked ? "POLYPHONE CLEAR" : "CHECK POLYPHONES"}</code></div>
        <blockquote class="audition-quote hero">「${esc(active.sample_text || "暂无试音样条文本")}」</blockquote>
        <div class="stem-card hero-stem" data-stem-card="${esc(active.id)}">
          <div class="stem-top">
            <span class="stem-label">${esc(active.role || active.character)} · ${esc(active.voice || "VOICE")}</span>
            <span class="eq-bars" aria-hidden="true"><i></i><i></i><i></i><i></i></span>
          </div>
          ${
            active.sample_audio_src
              ? `<audio id="castingAudio" src="${esc(active.sample_audio_src)}" controls preload="metadata" data-stem-audio="${esc(active.id)}"></audio>`
              : `<div class="mono muted" style="padding:8px 0;">PENDING AUDITION WAV // 待生成试音样条</div>`
          }
        </div>
        ${soundDesign ? `<div class="slate-sub"><b>全片声音架构：</b>${esc(soundDesign)}</div>` : ""}
      </div>`;
      bindStageMediaEvents();
    }
    if (inspector) {
      inspector.innerHTML = renderCastingInspectorInner(vm, active);
    }
    for (const item of document.querySelectorAll<HTMLElement>(
      "#castingRail .rail-item",
    )) {
      const idx = Number(item.dataset.idx);
      const isAct = idx === vm.selectedCastingIdx;
      item.classList.toggle("active", isAct);
      if (isAct) item.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    const counter = document.querySelector(".pane-rail .pane-head code");
    if (counter)
      counter.textContent = `${vm.selectedCastingIdx + 1}/${cast.length}`;
    return;
  }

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

  if (
    vm.activePhase === "casting" ||
    vm.activePhase === "mixing" ||
    vm.activePhase === "mastering"
  ) {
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
  if (kbdEl) kbdEl.innerHTML = renderKbdHint(vm);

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
    const opt = getDecisionOption(phase, vm.getDecision(id, phase));
    cell.dataset.tone = opt?.tone ?? "";
  }

  const noteBtn = document.getElementById("directorNoteBtn");
  noteBtn?.classList.toggle(
    "has-dot",
    Boolean(vm.getPhaseState(phase).directorNote.trim()),
  );
}

function patchSelection(): void {
  if (vm.activePhase === "script" && vm.scriptLayout === "console") {
    const shots = vm.envelope?.project.shots ?? [];
    const active = shots[vm.selectedScriptIdx];
    if (!active) return;

    const code = document.getElementById("scriptHeroCode");
    const scene = document.getElementById("scriptHeroScene");
    const meta = document.getElementById("scriptHeroMeta");
    const frame = document.getElementById("scriptHeroFrame");
    const zoomBtn = document.getElementById(
      "scriptZoomBtn",
    ) as HTMLButtonElement | null;
    const inspector = document.getElementById("scriptInspector");

    if (code) code.textContent = active.id;
    if (scene) scene.textContent = active.scene || "";
    if (meta) {
      meta.textContent = `${active.timecode || ""} · ${active.duration || ""}S · ${active.shot_size || ""}`;
    }
    if (frame) {
      frame.innerHTML = `${
        active.keyframe_src
          ? `<img id="scriptHeroImg" src="${esc(active.keyframe_src)}" alt="${esc(active.id)} 分镜关键帧" data-action="lightbox" data-src="${esc(active.keyframe_src)}" data-cap="${esc(active.id)} · ${esc(active.scene || "")} (分镜关键帧)" data-meta="${esc(active.shot_size || "")} · ${esc(active.camera || "")}" />`
          : `<div class="keyframe-pending-hero mono muted">KEYFRAME PENDING // 分镜文字确认后生成关键帧</div>`
      }${renderOpticalGuide(vm.opticalGuideOn)}`;
    }
    if (zoomBtn) {
      zoomBtn.disabled = !active.keyframe_src;
      zoomBtn.dataset.src = active.keyframe_src || "";
      zoomBtn.dataset.cap = `${active.id} · ${active.scene || ""} (分镜关键帧)`;
      zoomBtn.dataset.meta = `${active.shot_size || ""} · ${active.camera || ""}`;
    }
    if (inspector) {
      inspector.innerHTML = renderScriptInspectorInner(vm, active);
    }
    for (const item of document.querySelectorAll<HTMLElement>(
      "#scriptRail .rail-item",
    )) {
      const idx = Number(item.dataset.idx);
      const isAct = idx === vm.selectedScriptIdx;
      item.classList.toggle("active", isAct);
      if (isAct) item.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    for (const cell of document.querySelectorAll<HTMLElement>(
      "#scriptFilmstrip .fs-cell",
    )) {
      cell.classList.toggle(
        "active",
        Number(cell.dataset.idx) === vm.selectedScriptIdx,
      );
    }
    const counter = document.querySelector(".pane-rail .pane-head code");
    if (counter)
      counter.textContent = `${vm.selectedScriptIdx + 1}/${shots.length}`;
    return;
  }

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

  if (vm.activePhase === "casting" && vm.castingLayout === "console") {
    const cast = vm.envelope?.project.cast ?? [];
    const active = cast[vm.selectedCastingIdx];
    if (!active) return;

    const code = document.getElementById("castingHeroCode");
    const ch = document.getElementById("castingHeroChar");
    const meta = document.getElementById("castingHeroMeta");
    const center = document.getElementById("castingCenter");
    const inspector = document.getElementById("castingInspector");

    if (code) code.textContent = active.id;
    if (ch) ch.textContent = active.character;
    if (meta) {
      meta.textContent = `${active.voice || ""} · ${active.model || "Gemini 3.8 Flash TTS"}`;
    }
    if (center) {
      const soundDesign = vm.envelope?.project.sound_design;
      center.innerHTML = `${
        active.avatar_src
          ? `<div class="casting-portrait-frame">
              <img src="${esc(active.avatar_src)}" alt="${esc(active.character)}" data-action="lightbox" data-src="${esc(active.avatar_src)}" data-cap="${esc(active.character)} · 定妆参考" />
            </div>`
          : ""
      }
      <div class="casting-audition-deck">
        <div class="cell-head"><span>AUDITION LINE // 试音样条台词</span><code class="mono">${active.polyphone_checked ? "POLYPHONE CLEAR" : "CHECK POLYPHONES"}</code></div>
        <blockquote class="audition-quote hero">「${esc(active.sample_text || "暂无试音样条文本")}」</blockquote>
        <div class="stem-card hero-stem" data-stem-card="${esc(active.id)}">
          <div class="stem-top">
            <span class="stem-label">${esc(active.role || active.character)} · ${esc(active.voice || "VOICE")}</span>
            <span class="eq-bars" aria-hidden="true"><i></i><i></i><i></i><i></i></span>
          </div>
          ${
            active.sample_audio_src
              ? `<audio id="castingAudio" src="${esc(active.sample_audio_src)}" controls preload="metadata" data-stem-audio="${esc(active.id)}"></audio>`
              : `<div class="mono muted" style="padding:8px 0;">PENDING AUDITION WAV // 待生成试音样条</div>`
          }
        </div>
        ${soundDesign ? `<div class="slate-sub"><b>全片声音架构：</b>${esc(soundDesign)}</div>` : ""}
      </div>`;
      bindStageMediaEvents();
    }
    if (inspector) {
      inspector.innerHTML = renderCastingInspectorInner(vm, active);
    }
    for (const item of document.querySelectorAll<HTMLElement>(
      "#castingRail .rail-item",
    )) {
      const idx = Number(item.dataset.idx);
      const isAct = idx === vm.selectedCastingIdx;
      item.classList.toggle("active", isAct);
      if (isAct) item.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    const counter = document.querySelector(".pane-rail .pane-head code");
    if (counter)
      counter.textContent = `${vm.selectedCastingIdx + 1}/${cast.length}`;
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
  const prevBtn = document.getElementById("lbPrev");
  const nextBtn = document.getElementById("lbNext");
  if (!lb) return;
  lb.classList.toggle("open", Boolean(vm.lightbox));
  const multi = vm.lightboxGallery.length > 1;
  if (prevBtn) prevBtn.hidden = !multi;
  if (nextBtn) nextBtn.hidden = !multi;
  if (vm.lightbox) {
    if (img) {
      img.src = vm.lightbox.src;
      img.alt = vm.lightbox.caption;
    }
    if (cap) {
      const counter = multi
        ? `[${vm.lightboxIdx + 1}/${vm.lightboxGallery.length}] `
        : "";
      cap.textContent = `${counter}${vm.lightbox.caption}`;
    }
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
    case "script-layout": {
      const val = target.dataset.val;
      if (val === "console" || val === "wall" || val === "sheet") {
        vm.setScriptLayout(val);
      }
      break;
    }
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
    case "casting-layout":
      vm.setCastingLayout(target.dataset.val === "wall" ? "wall" : "console");
      break;
    case "dailies-layout":
      vm.setDailiesLayout(target.dataset.val === "wall" ? "wall" : "console");
      break;
    case "select-casting":
      vm.selectCasting(Number(target.dataset.idx));
      break;
    case "step-casting":
      vm.selectCasting(
        vm.selectedCastingIdx + (Number(target.dataset.delta) || 1),
      );
      break;
    case "select-script":
      vm.selectScript(Number(target.dataset.idx));
      break;
    case "step-script":
      vm.selectScript(
        vm.selectedScriptIdx + (Number(target.dataset.delta) || 1),
      );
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
        const gallery = getStageLightboxGallery();
        const inGallery = gallery.some((g) => g.src === src);
        vm.openLightbox(
          {
            src,
            caption: target.dataset.cap ?? "",
            meta: target.dataset.meta ?? "",
          },
          inGallery ? gallery : undefined,
        );
      }
      break;
    }
    case "step-lightbox":
      vm.stepLightbox(Number(target.dataset.delta) < 0 ? -1 : 1);
      break;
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

// Spatial 2D Directional Keyboard Control (True Up/Down vs Left/Right)
window.addEventListener("keydown", (ev) => {
  // 1. Lightbox takes priority: Left/Right flips images horizontally, ESC closes
  if (vm.lightbox) {
    if (ev.key === "Escape") {
      ev.preventDefault();
      vm.closeLightbox();
    } else if (ev.key === "ArrowLeft") {
      ev.preventDefault();
      vm.stepLightbox(-1);
    } else if (ev.key === "ArrowRight") {
      ev.preventDefault();
      vm.stepLightbox(1);
    }
    return;
  }

  const active = document.activeElement;
  if (active && (active.tagName === "INPUT" || active.tagName === "TEXTAREA"))
    return;

  // 2. Universal phase switching via [ / ] or Alt + Left/Right
  if (vm.route === "film") {
    if (ev.key === "[" || (ev.altKey && ev.key === "ArrowLeft")) {
      ev.preventDefault();
      vm.stepPhase(-1);
      return;
    }
    if (ev.key === "]" || (ev.altKey && ev.key === "ArrowRight")) {
      ev.preventDefault();
      vm.stepPhase(1);
      return;
    }
    if (ev.key.toLowerCase() === "g") {
      vm.toggleOpticalGuide();
      return;
    }
  }

  // 3. 2D Grid / Wall views (Script Wall, Lookdev Wall, Dailies Wall, Lobby Poster Wall)
  const grid = document.querySelector<HTMLElement>('[data-grid-nav="true"]');
  if (grid) {
    const cards = [...grid.querySelectorAll<HTMLElement>("[data-grid-card]")];
    if (cards.length > 0) {
      const cols = measureGridColumns(grid);
      const hasFocus = cards.some((c) => c.classList.contains("kbd-focus"));
      const cur = hasFocus ? vm.focusedGridIdx : -1;

      if (ev.key === "ArrowRight") {
        ev.preventDefault();
        applyGridFocus(grid, cur < 0 ? 0 : cur + 1);
        return;
      }
      if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        applyGridFocus(grid, cur < 0 ? 0 : cur - 1);
        return;
      }
      if (ev.key === "ArrowDown") {
        ev.preventDefault();
        applyGridFocus(grid, cur < 0 ? 0 : cur + cols);
        return;
      }
      if (ev.key === "ArrowUp") {
        ev.preventDefault();
        applyGridFocus(grid, cur < 0 ? 0 : cur - cols);
        return;
      }
      if (ev.key === "Enter" && cur >= 0 && cur < cards.length) {
        ev.preventDefault();
        const card = cards[cur];
        if (card.dataset.issueCard) {
          void vm.openIssue(card.dataset.issueCard, "script");
          return;
        }
        const img = card.querySelector<HTMLElement>('[data-action="lightbox"]');
        if (img) {
          img.click();
          return;
        }
        const aud = card.querySelector<HTMLAudioElement>("audio");
        if (aud) {
          if (aud.paused) void aud.play().catch(() => {});
          else aud.pause();
          return;
        }
        const vid = card.querySelector<HTMLVideoElement>("video");
        if (vid) {
          if (vid.paused) void vid.play().catch(() => {});
          else vid.pause();
        }
        return;
      }
      if (
        vm.route === "film" &&
        cur >= 0 &&
        cur < cards.length &&
        ["1", "2", "3", "4"].includes(ev.key)
      ) {
        const cardId = cards[cur].dataset.card;
        const opt = PHASE_MAP[vm.activePhase].decisions[Number(ev.key) - 1];
        if (cardId && opt) vm.setDecision(cardId, opt.value, vm.activePhase);
        return;
      }
    }
  }

  if (vm.route !== "film") return;

  // 4. Phase 01 Storyboard Console: Up/Down = vertical shot rail, Left/Right = horizontal phase switch
  if (vm.activePhase === "script" && vm.scriptLayout === "console") {
    const shots = vm.envelope?.project.shots ?? [];
    if (ev.key === "ArrowDown") {
      ev.preventDefault();
      vm.selectScript(vm.selectedScriptIdx + 1);
    } else if (ev.key === "ArrowUp") {
      ev.preventDefault();
      vm.selectScript(vm.selectedScriptIdx - 1);
    } else if (ev.key === "ArrowRight") {
      ev.preventDefault();
      vm.stepPhase(1);
    } else if (ev.key === "ArrowLeft") {
      ev.preventDefault();
      vm.stepPhase(-1);
    } else if (ev.key.toLowerCase() === "f") {
      const cur = shots[vm.selectedScriptIdx];
      if (cur?.keyframe_src) {
        vm.openLightbox(
          {
            src: cur.keyframe_src,
            caption: `${cur.id} · ${cur.scene || ""} (分镜关键帧)`,
            meta: `${cur.shot_size || ""} · ${cur.camera || ""}`,
          },
          getStageLightboxGallery(),
        );
      }
    } else if (["1", "2", "3", "4"].includes(ev.key)) {
      const opt = PHASE_MAP.script.decisions[Number(ev.key) - 1];
      const cur = shots[vm.selectedScriptIdx];
      if (opt && cur) vm.setDecision(cur.id, opt.value, "script");
    }
    return;
  }

  // 5. Phase 02 Lookdev Console: Up/Down = vertical asset rail, Left/Right = horizontal phase switch
  if (vm.activePhase === "lookdev" && vm.lookdevLayout === "console") {
    const assets = vm.envelope?.project.assets ?? [];
    if (ev.key === "ArrowDown") {
      ev.preventDefault();
      vm.selectLookdev(vm.selectedLookdevIdx + 1);
    } else if (ev.key === "ArrowUp") {
      ev.preventDefault();
      vm.selectLookdev(vm.selectedLookdevIdx - 1);
    } else if (ev.key === "ArrowRight") {
      ev.preventDefault();
      vm.stepPhase(1);
    } else if (ev.key === "ArrowLeft") {
      ev.preventDefault();
      vm.stepPhase(-1);
    } else if (ev.key.toLowerCase() === "f") {
      const cur = assets[vm.selectedLookdevIdx];
      if (cur?.src) {
        vm.openLightbox(
          {
            src: cur.src,
            caption: `${cur.id} · ${cur.role || ""}`,
            meta: cur.model,
          },
          getStageLightboxGallery(),
        );
      }
    } else if (["1", "2", "3", "4"].includes(ev.key)) {
      const opt = PHASE_MAP.lookdev.decisions[Number(ev.key) - 1];
      const cur = assets[vm.selectedLookdevIdx];
      if (opt && cur) vm.setDecision(cur.id, opt.value, "lookdev");
    }
    return;
  }

  // 5B. Phase 03 Voice Casting Console: Up/Down = vertical voice roster, Left/Right = horizontal phase switch, Space = play/pause audition
  if (vm.activePhase === "casting" && vm.castingLayout === "console") {
    const cast = vm.envelope?.project.cast ?? [];
    const au = document.getElementById(
      "castingAudio",
    ) as HTMLAudioElement | null;
    if (ev.key === " " && au) {
      ev.preventDefault();
      if (au.paused) void au.play().catch(() => {});
      else au.pause();
    } else if (ev.key === "ArrowDown") {
      ev.preventDefault();
      vm.selectCasting(vm.selectedCastingIdx + 1);
    } else if (ev.key === "ArrowUp") {
      ev.preventDefault();
      vm.selectCasting(vm.selectedCastingIdx - 1);
    } else if (ev.key === "ArrowRight") {
      ev.preventDefault();
      vm.stepPhase(1);
    } else if (ev.key === "ArrowLeft") {
      ev.preventDefault();
      vm.stepPhase(-1);
    } else if (["1", "2", "3", "4"].includes(ev.key)) {
      const opt = PHASE_MAP.casting.decisions[Number(ev.key) - 1];
      const cur = cast[vm.selectedCastingIdx];
      if (opt && cur) vm.setDecision(cur.id, opt.value, "casting");
    }
    return;
  }

  // 6. Phase 04 Dailies Console: Up/Down = vertical reel queue, Left/Right = horizontal video seek
  if (vm.activePhase === "casting" && vm.castingLayout === "console") {
    const cast = vm.envelope?.project.cast ?? [];
    const active = cast[vm.selectedCastingIdx];
    if (!active) return;

    const code = document.getElementById("castingHeroCode");
    const ch = document.getElementById("castingHeroChar");
    const meta = document.getElementById("castingHeroMeta");
    const center = document.getElementById("castingCenter");
    const inspector = document.getElementById("castingInspector");

    if (code) code.textContent = active.id;
    if (ch) ch.textContent = active.character;
    if (meta) {
      meta.textContent = `${active.voice || ""} · ${active.model || "Gemini 3.8 Flash TTS"}`;
    }
    if (center) {
      const soundDesign = vm.envelope?.project.sound_design;
      center.innerHTML = `${
        active.avatar_src
          ? `<div class="casting-portrait-frame">
              <img src="${esc(active.avatar_src)}" alt="${esc(active.character)}" data-action="lightbox" data-src="${esc(active.avatar_src)}" data-cap="${esc(active.character)} · 定妆参考" />
            </div>`
          : ""
      }
      <div class="casting-audition-deck">
        <div class="cell-head"><span>AUDITION LINE // 试音样条台词</span><code class="mono">${active.polyphone_checked ? "POLYPHONE CLEAR" : "CHECK POLYPHONES"}</code></div>
        <blockquote class="audition-quote hero">「${esc(active.sample_text || "暂无试音样条文本")}」</blockquote>
        <div class="stem-card hero-stem" data-stem-card="${esc(active.id)}">
          <div class="stem-top">
            <span class="stem-label">${esc(active.role || active.character)} · ${esc(active.voice || "VOICE")}</span>
            <span class="eq-bars" aria-hidden="true"><i></i><i></i><i></i><i></i></span>
          </div>
          ${
            active.sample_audio_src
              ? `<audio id="castingAudio" src="${esc(active.sample_audio_src)}" controls preload="metadata" data-stem-audio="${esc(active.id)}"></audio>`
              : `<div class="mono muted" style="padding:8px 0;">PENDING AUDITION WAV // 待生成试音样条</div>`
          }
        </div>
        ${soundDesign ? `<div class="slate-sub"><b>全片声音架构：</b>${esc(soundDesign)}</div>` : ""}
      </div>`;
      bindStageMediaEvents();
    }
    if (inspector) {
      inspector.innerHTML = renderCastingInspectorInner(vm, active);
    }
    for (const item of document.querySelectorAll<HTMLElement>(
      "#castingRail .rail-item",
    )) {
      const idx = Number(item.dataset.idx);
      const isAct = idx === vm.selectedCastingIdx;
      item.classList.toggle("active", isAct);
      if (isAct) item.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    const counter = document.querySelector(".pane-rail .pane-head code");
    if (counter)
      counter.textContent = `${vm.selectedCastingIdx + 1}/${cast.length}`;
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
    } else if (ev.key === "ArrowDown") {
      ev.preventDefault();
      vm.selectDailies(vm.selectedDailiesIdx + 1, true);
    } else if (ev.key === "ArrowUp") {
      ev.preventDefault();
      vm.selectDailies(vm.selectedDailiesIdx - 1, true);
    } else if (ev.key === "ArrowRight" && player) {
      ev.preventDefault();
      seekVideo(player, ev.shiftKey ? 1 / 24 : 1, "dailiesTC");
    } else if (ev.key === "ArrowLeft" && player) {
      ev.preventDefault();
      seekVideo(player, ev.shiftKey ? -1 / 24 : -1, "dailiesTC");
    } else if (["1", "2", "3", "4"].includes(ev.key)) {
      const opt = PHASE_MAP.dailies.decisions[Number(ev.key) - 1];
      const cur = playable[vm.selectedDailiesIdx];
      if (opt && cur) vm.setDecision(cur.id, opt.value, "dailies");
    }
    return;
  }

  // 7. Phase 04 & 05 Master Screening: Space = play/pause, Left/Right = horizontal video seek
  if (
    vm.activePhase === "casting" ||
    vm.activePhase === "mixing" ||
    vm.activePhase === "mastering"
  ) {
    const mv = document.getElementById(
      "masterVideo",
    ) as HTMLVideoElement | null;
    if (!mv) return;
    if (ev.key === " ") {
      ev.preventDefault();
      if (mv.paused) void mv.play().catch(() => {});
      else mv.pause();
    } else if (ev.key === "ArrowRight") {
      ev.preventDefault();
      seekVideo(mv, ev.shiftKey ? 1 / 24 : 1, "masterTC");
    } else if (ev.key === "ArrowLeft") {
      ev.preventDefault();
      seekVideo(mv, ev.shiftKey ? -1 / 24 : -1, "masterTC");
    }
  }
});

vm.subscribe(render);
void vm.init();
