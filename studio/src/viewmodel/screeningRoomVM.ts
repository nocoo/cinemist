import {
  getPhaseIndex,
  getPrimaryApproveValue,
  isPhaseKey,
  PHASE_MAP,
  PHASES,
  type PhaseKey,
} from "../model/phases";
import { ReviewStore } from "../model/reviewStore";
import {
  getTrackedIds,
  type MediaLayoutMode,
  type PhaseReviewState,
  type ProjectEnvelope,
  type ScriptFilterMode,
  type ScriptLayoutMode,
  type SyncState,
  type ThemeMode,
} from "../model/types";

export interface LightboxPayload {
  src: string;
  caption: string;
  meta?: string;
}

export interface ToastPayload {
  message: string;
  tone: "signal" | "ok" | "cyan";
}

type Listener = (reason: ChangeReason) => void;

export type ChangeReason =
  | "init"
  | "project"
  | "phase"
  | "selection"
  | "review"
  | "layout"
  | "theme"
  | "guide"
  | "lightbox"
  | "sync";

export class ScreeningRoomViewModel {
  envelope: ProjectEnvelope | null = null;
  errorMessage = "";
  syncState: SyncState = "loading";
  activePhase: PhaseKey = "script";
  theme: ThemeMode = ReviewStore.loadTheme();

  // Interactive per-stage view state
  selectedLookdevIdx = 0;
  selectedDailiesIdx = 0;
  dailiesAutoplayPending = false;
  scriptLayout: ScriptLayoutMode = "grid";
  scriptFilter: ScriptFilterMode = "all";
  lookdevLayout: MediaLayoutMode = "console";
  dailiesLayout: MediaLayoutMode = "console";
  opticalGuideOn = false;
  directorNoteOpen = false;
  lightbox: LightboxPayload | null = null;
  toast: ToastPayload | null = null;

  private store: ReviewStore | null = null;
  private phaseStates: Partial<Record<PhaseKey, PhaseReviewState>> = {};
  private listeners = new Set<Listener>();
  private toastTimer: ReturnType<typeof setTimeout> | null = null;

  subscribe(listener: Listener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  private emit(reason: ChangeReason): void {
    for (const listener of this.listeners) {
      listener(reason);
    }
  }

  async init(): Promise<void> {
    this.applyThemeDom();
    this.readHashPhase();
    window.addEventListener("hashchange", () => {
      if (this.readHashPhase()) this.emit("phase");
    });

    await this.fetchProject(false);

    if (import.meta.hot) {
      import.meta.hot.on("movie:project-updated", () => {
        void this.fetchProject(true);
      });
    }
  }

  async fetchProject(isHotUpdate: boolean): Promise<void> {
    if (!isHotUpdate) {
      this.syncState = "loading";
      this.emit("sync");
    }
    try {
      const res = await fetch(`/api/project?t=${Date.now()}`, {
        cache: "no-store",
      });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}: ${await res.text()}`);
      }
      const env = (await res.json()) as ProjectEnvelope;
      const isNewProject =
        !this.envelope || this.envelope.project.id !== env.project.id;
      this.envelope = env;
      this.errorMessage = "";

      if (isNewProject || !this.store) {
        this.store = new ReviewStore(env.project);
        this.phaseStates = {};
        for (const def of PHASES) {
          this.phaseStates[def.key] = this.store.load(def.key);
        }
      }

      if (!env.availability[this.activePhase]) {
        const firstAvailable =
          PHASES.find((p) => env.availability[p.key])?.key ?? "script";
        this.activePhase = firstAvailable;
      }

      const assetCount = env.project.assets?.length ?? 0;
      const playableCount = this.getPlayableShots().length;
      if (assetCount > 0 && this.selectedLookdevIdx >= assetCount)
        this.selectedLookdevIdx = 0;
      if (playableCount > 0 && this.selectedDailiesIdx >= playableCount)
        this.selectedDailiesIdx = 0;

      this.syncState = isHotUpdate ? "updated" : "live";
      this.updateTitle();
      this.emit(isHotUpdate ? "project" : "init");

      if (isHotUpdate) {
        this.showToast("片源已动态热更新 · 审片批注保持同步", "cyan");
        setTimeout(() => {
          if (this.syncState === "updated") {
            this.syncState = "live";
            this.emit("sync");
          }
        }, 2600);
      }
    } catch (err) {
      this.syncState = "error";
      this.errorMessage = err instanceof Error ? err.message : String(err);
      this.emit("sync");
    }
  }

  private readHashPhase(): boolean {
    const raw = window.location.hash.replace(/^#\/?/, "").trim();
    if (isPhaseKey(raw) && raw !== this.activePhase) {
      this.activePhase = raw;
      return true;
    }
    return false;
  }

  private updateTitle(): void {
    const title = this.envelope?.project.title || "Movie Maker";
    const def = PHASE_MAP[this.activePhase];
    document.title = `${def.index} ${def.shortLabel} · 《${title}》 DI 审片控制台`;
  }

  setPhase(phase: PhaseKey): void {
    if (this.envelope && !this.envelope.availability[phase]) return;
    if (phase === this.activePhase) return;
    this.activePhase = phase;
    this.dailiesAutoplayPending = false;
    window.history.replaceState(null, "", `#${phase}`);
    this.updateTitle();
    this.emit("phase");
  }

  stepPhase(delta: -1 | 1): void {
    if (!this.envelope) return;
    const idx = getPhaseIndex(this.activePhase);
    let next = idx + delta;
    while (next >= 0 && next < PHASES.length) {
      const candidate = PHASES[next].key;
      if (this.envelope.availability[candidate]) {
        this.setPhase(candidate);
        return;
      }
      next += delta;
    }
  }

  getAdjacentPhase(delta: -1 | 1): PhaseKey | null {
    if (!this.envelope) return null;
    const idx = getPhaseIndex(this.activePhase);
    const next = idx + delta;
    if (next < 0 || next >= PHASES.length) return null;
    const key = PHASES[next].key;
    return this.envelope.availability[key] ? key : null;
  }

  toggleTheme(): void {
    this.theme = this.theme === "dark" ? "light" : "dark";
    ReviewStore.saveTheme(this.theme);
    this.applyThemeDom();
    this.emit("theme");
  }

  private applyThemeDom(): void {
    document.documentElement.dataset.theme = this.theme;
  }

  toggleOpticalGuide(): void {
    this.opticalGuideOn = !this.opticalGuideOn;
    this.emit("guide");
  }

  setScriptLayout(mode: ScriptLayoutMode): void {
    if (this.scriptLayout === mode) return;
    this.scriptLayout = mode;
    this.emit("layout");
  }

  setScriptFilter(filter: ScriptFilterMode): void {
    if (this.scriptFilter === filter) return;
    this.scriptFilter = filter;
    this.emit("layout");
  }

  setLookdevLayout(mode: MediaLayoutMode): void {
    if (this.lookdevLayout === mode) return;
    this.lookdevLayout = mode;
    this.emit("layout");
  }

  setDailiesLayout(mode: MediaLayoutMode): void {
    if (this.dailiesLayout === mode) return;
    this.dailiesLayout = mode;
    this.emit("layout");
  }

  selectLookdev(index: number): void {
    const count = this.envelope?.project.assets?.length ?? 0;
    if (count === 0) return;
    this.selectedLookdevIdx = ((index % count) + count) % count;
    this.emit("selection");
  }

  getPlayableShots() {
    return (this.envelope?.project.shots ?? []).filter((s) =>
      Boolean(s.hd_src || s.clip_src),
    );
  }

  selectDailies(index: number, autoplay = false): void {
    const count = this.getPlayableShots().length;
    if (count === 0) return;
    this.selectedDailiesIdx = ((index % count) + count) % count;
    this.dailiesAutoplayPending = autoplay;
    this.emit("selection");
  }

  toggleDirectorNoteDrawer(): void {
    this.directorNoteOpen = !this.directorNoteOpen;
    this.emit("layout");
  }

  openLightbox(payload: LightboxPayload): void {
    this.lightbox = payload;
    this.emit("lightbox");
  }

  closeLightbox(): void {
    if (!this.lightbox) return;
    this.lightbox = null;
    this.emit("lightbox");
  }

  getPhaseState(phase: PhaseKey = this.activePhase): PhaseReviewState {
    if (!this.phaseStates[phase]) {
      this.phaseStates[phase] = this.store?.load(phase) ?? {
        items: {},
        edits: {},
        directorNote: "",
      };
    }
    return this.phaseStates[phase]!;
  }

  getDecision(id: string, phase: PhaseKey = this.activePhase): string {
    return this.getPhaseState(phase).items[id]?.decision ?? "";
  }

  getNote(id: string, phase: PhaseKey = this.activePhase): string {
    return this.getPhaseState(phase).items[id]?.note ?? "";
  }

  getEdit(
    id: string,
    field: string,
    fallback: string | number | undefined,
  ): string {
    const ed = this.getPhaseState(this.activePhase).edits[id];
    if (ed && field in ed) return ed[field];
    return fallback === undefined || fallback === null ? "" : String(fallback);
  }

  setDecision(
    id: string,
    value: string,
    phase: PhaseKey = this.activePhase,
  ): void {
    const st = this.getPhaseState(phase);
    const cur = st.items[id] ?? { decision: "", note: "" };
    cur.decision = cur.decision === value ? "" : value;
    st.items[id] = cur;
    this.store?.save(phase, st);
    this.emit("review");
  }

  setNote(id: string, note: string, phase: PhaseKey = this.activePhase): void {
    const st = this.getPhaseState(phase);
    const cur = st.items[id] ?? { decision: "", note: "" };
    cur.note = note;
    st.items[id] = cur;
    this.store?.save(phase, st);
    this.emit("review");
  }

  setFieldEdit(id: string, field: string, value: string): void {
    const st = this.getPhaseState(this.activePhase);
    st.edits[id] = st.edits[id] ?? {};
    st.edits[id][field] = value;
    this.store?.save(this.activePhase, st);
    this.emit("review");
  }

  setDirectorNote(note: string): void {
    const st = this.getPhaseState(this.activePhase);
    st.directorNote = note;
    this.store?.save(this.activePhase, st);
    this.emit("review");
  }

  approveRemaining(): void {
    if (!this.envelope) return;
    const ids = getTrackedIds(this.activePhase, this.envelope.project);
    const okVal = getPrimaryApproveValue(this.activePhase);
    const st = this.getPhaseState(this.activePhase);
    let updated = 0;
    for (const id of ids) {
      const cur = st.items[id] ?? { decision: "", note: "" };
      if (!cur.decision) {
        cur.decision = okVal;
        st.items[id] = cur;
        updated += 1;
      }
    }
    this.store?.save(this.activePhase, st);
    this.emit("review");
    this.showToast(
      updated > 0
        ? `已批量签核 ${updated} 项未审内容`
        : "当前工序所有条目均已签核",
      "ok",
    );
  }

  getPhaseProgress(phase: PhaseKey): { done: number; total: number } {
    if (!this.envelope) return { done: 0, total: 0 };
    const ids = getTrackedIds(phase, this.envelope.project);
    const st = this.getPhaseState(phase);
    const done = ids.filter((id) => Boolean(st.items[id]?.decision)).length;
    return { done, total: ids.length };
  }

  async copyPhaseNotes(): Promise<void> {
    if (!this.envelope || !this.store) return;
    const md = this.store.formatPhaseMarkdown(
      this.activePhase,
      this.envelope.project,
      this.getPhaseState(this.activePhase),
    );
    await this.copyText(
      md,
      `已复制「${PHASE_MAP[this.activePhase].shortLabel}」修改单 · 可直接粘回对话`,
    );
  }

  async copyFullNotes(): Promise<void> {
    if (!this.envelope || !this.store) return;
    const md = this.store.formatFullMarkdown(this.envelope.project);
    await this.copyText(md, "已复制全流程审片总单（Markdown）");
  }

  private async copyText(text: string, okMessage: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(text);
      this.showToast(okMessage, "signal");
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      this.showToast(okMessage, "signal");
    }
  }

  showToast(message: string, tone: ToastPayload["tone"] = "signal"): void {
    this.toast = { message, tone };
    this.emit("sync");
    if (this.toastTimer) clearTimeout(this.toastTimer);
    this.toastTimer = setTimeout(() => {
      this.toast = null;
      this.emit("sync");
    }, 2800);
  }
}
