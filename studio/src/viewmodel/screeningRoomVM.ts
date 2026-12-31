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
  type AppRoute,
  type CatalogEnvelope,
  type LobbyFilterMode,
  type LobbyLayoutMode,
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
  | "route"
  | "catalog"
  | "project"
  | "phase"
  | "selection"
  | "review"
  | "layout"
  | "theme"
  | "guide"
  | "lightbox"
  | "sync";

interface ParsedHash {
  route: AppRoute;
  issueId: string | null;
  phase: PhaseKey;
}

export function parseHashRoute(hash: string): ParsedHash {
  const cleaned = hash.replace(/^#\/?/, "").trim();
  if (!cleaned) {
    return { route: "lobby", issueId: null, phase: "script" };
  }
  const parts = cleaned.split("/").filter(Boolean);
  if (parts[0] === "film" && parts[1]) {
    const issueId = decodeURIComponent(parts[1]);
    const phase = parts[2] && isPhaseKey(parts[2]) ? parts[2] : "script";
    return { route: "film", issueId, phase };
  }
  return { route: "lobby", issueId: null, phase: "script" };
}

export class ScreeningRoomViewModel {
  route: AppRoute = "lobby";
  catalog: CatalogEnvelope | null = null;
  activeIssueId: string | null = null;
  envelope: ProjectEnvelope | null = null;
  errorMessage = "";
  syncState: SyncState = "loading";
  activePhase: PhaseKey = "script";
  theme: ThemeMode = ReviewStore.loadTheme();

  // Lobby state
  lobbyLayout: LobbyLayoutMode = "showcase";
  lobbyFilter: LobbyFilterMode = "all";
  lobbyQuery = "";

  // Screening room state
  selectedScriptIdx = 0;
  selectedLookdevIdx = 0;
  selectedCastingIdx = 0;
  selectedDailiesIdx = 0;
  focusedGridIdx = 0;
  dailiesAutoplayPending = false;
  scriptLayout: ScriptLayoutMode = "console";
  scriptFilter: ScriptFilterMode = "all";
  lookdevLayout: MediaLayoutMode = "console";
  castingLayout: MediaLayoutMode = "console";
  dailiesLayout: MediaLayoutMode = "console";
  opticalGuideOn = false;
  directorNoteOpen = false;
  lightbox: LightboxPayload | null = null;
  lightboxGallery: LightboxPayload[] = [];
  lightboxIdx = -1;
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
    const parsed = parseHashRoute(window.location.hash);
    this.route = parsed.route;
    this.activeIssueId = parsed.issueId;
    this.activePhase = parsed.phase;

    window.addEventListener("hashchange", () => {
      void this.handleHashChange();
    });

    await this.refreshAll(false);

    if (import.meta.hot) {
      import.meta.hot.on("movie:library-updated", () => {
        void this.refreshAll(true);
      });
    }
  }

  private async handleHashChange(): Promise<void> {
    const parsed = parseHashRoute(window.location.hash);
    if (parsed.route === "lobby") {
      this.route = "lobby";
      this.directorNoteOpen = false;
      this.updateTitle();
      this.emit("route");
      return;
    }
    if (parsed.issueId) {
      const sameIssue =
        parsed.issueId === this.activeIssueId && this.envelope !== null;
      this.route = "film";
      this.activeIssueId = parsed.issueId;
      this.activePhase = parsed.phase;
      if (sameIssue) {
        this.updateTitle();
        this.emit("phase");
      } else {
        await this.fetchIssue(parsed.issueId, false);
        this.emit("route");
      }
    }
  }

  async refreshAll(isHotUpdate: boolean): Promise<void> {
    if (!isHotUpdate) {
      this.syncState = "loading";
      this.emit("sync");
    }
    try {
      const res = await fetch(`/api/catalog?t=${Date.now()}`, {
        cache: "no-store",
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}: ${await res.text()}`);
      this.catalog = (await res.json()) as CatalogEnvelope;
      this.errorMessage = "";

      if (this.route === "film" && this.activeIssueId) {
        await this.fetchIssue(this.activeIssueId, isHotUpdate);
      } else {
        this.syncState = isHotUpdate ? "updated" : "live";
        this.updateTitle();
        this.emit(isHotUpdate ? "catalog" : "init");
      }

      if (isHotUpdate) {
        this.showToast("片库与片源已自动热更新", "cyan");
        setTimeout(() => {
          if (this.syncState === "updated") {
            this.syncState = "live";
            this.emit("sync");
          }
        }, 2500);
      }
    } catch (err) {
      this.syncState = "error";
      this.errorMessage = err instanceof Error ? err.message : String(err);
      this.emit("sync");
    }
  }

  async fetchIssue(issueId: string, isHotUpdate: boolean): Promise<void> {
    const res = await fetch(
      `/api/issues/${encodeURIComponent(issueId)}?t=${Date.now()}`,
      {
        cache: "no-store",
      },
    );
    if (!res.ok) {
      this.route = "lobby";
      this.activeIssueId = null;
      this.envelope = null;
      window.history.replaceState(null, "", "#/");
      this.showToast(`未找到该期片源：${issueId}`, "signal");
      this.syncState = "live";
      this.updateTitle();
      this.emit("route");
      return;
    }

    const env = (await res.json()) as ProjectEnvelope;
    const isNewIssue = !this.envelope || this.envelope.issueId !== env.issueId;
    this.envelope = env;
    this.activeIssueId = env.issueId;

    if (isNewIssue || !this.store) {
      this.store = new ReviewStore(env.project);
      this.phaseStates = {};
      for (const def of PHASES) {
        this.phaseStates[def.key] = this.store.load(def.key);
      }
      this.selectedScriptIdx = 0;
      this.selectedLookdevIdx = 0;
      this.selectedCastingIdx = 0;
      this.selectedDailiesIdx = 0;
      this.focusedGridIdx = 0;
      this.directorNoteOpen = false;
    }

    if (!env.availability[this.activePhase]) {
      const firstAvailable =
        PHASES.find((p) => env.availability[p.key])?.key ?? "script";
      this.activePhase = firstAvailable;
    }

    const shotCount = env.project.shots?.length ?? 0;
    const assetCount = env.project.assets?.length ?? 0;
    const castCount = env.project.cast?.length ?? 0;
    const playableCount = this.getPlayableShots().length;
    if (shotCount > 0 && this.selectedScriptIdx >= shotCount)
      this.selectedScriptIdx = 0;
    if (assetCount > 0 && this.selectedLookdevIdx >= assetCount)
      this.selectedLookdevIdx = 0;
    if (castCount > 0 && this.selectedCastingIdx >= castCount)
      this.selectedCastingIdx = 0;
    if (playableCount > 0 && this.selectedDailiesIdx >= playableCount)
      this.selectedDailiesIdx = 0;

    this.syncState = isHotUpdate ? "updated" : "live";
    this.updateTitle();
    this.emit(isHotUpdate ? "project" : "route");
  }

  async openIssue(issueId: string, phase: PhaseKey = "script"): Promise<void> {
    this.route = "film";
    this.activeIssueId = issueId;
    this.activePhase = phase;
    window.history.pushState(
      null,
      "",
      `#/film/${encodeURIComponent(issueId)}/${phase}`,
    );
    if (this.envelope && this.envelope.issueId === issueId) {
      this.updateTitle();
      this.emit("route");
      return;
    }
    this.syncState = "loading";
    this.emit("sync");
    try {
      await this.fetchIssue(issueId, false);
    } catch (err) {
      this.syncState = "error";
      this.errorMessage = err instanceof Error ? err.message : String(err);
      this.emit("sync");
    }
  }

  goLobby(): void {
    if (this.route === "lobby") return;
    this.route = "lobby";
    this.directorNoteOpen = false;
    window.history.pushState(null, "", "#/");
    this.updateTitle();
    this.emit("route");
  }

  private updateTitle(): void {
    if (this.route === "lobby") {
      document.title = "剧目放映厅 · Movie Maker DI Studio";
      return;
    }
    const title = this.envelope?.project.title || "Movie Maker";
    const def = PHASE_MAP[this.activePhase];
    document.title = `${def.index} ${def.shortLabel} · 《${title}》 DI 审片室`;
  }

  setLobbyLayout(mode: LobbyLayoutMode): void {
    if (this.lobbyLayout === mode) return;
    this.lobbyLayout = mode;
    this.emit("layout");
  }

  setLobbyFilter(filter: LobbyFilterMode): void {
    if (this.lobbyFilter === filter) return;
    this.lobbyFilter = filter;
    this.emit("layout");
  }

  setLobbyQuery(query: string): void {
    this.lobbyQuery = query;
    this.emit("layout");
  }

  setPhase(phase: PhaseKey): void {
    if (this.envelope && !this.envelope.availability[phase]) return;
    if (phase === this.activePhase) return;
    this.activePhase = phase;
    this.dailiesAutoplayPending = false;
    if (this.activeIssueId) {
      window.history.replaceState(
        null,
        "",
        `#/film/${encodeURIComponent(this.activeIssueId)}/${phase}`,
      );
    }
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
    let next = idx + delta;
    while (next >= 0 && next < PHASES.length) {
      const key = PHASES[next].key;
      if (this.envelope.availability[key]) return key;
      next += delta;
    }
    return null;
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
    this.focusedGridIdx = 0;
    this.emit("layout");
  }

  setScriptFilter(filter: ScriptFilterMode): void {
    if (this.scriptFilter === filter) return;
    this.scriptFilter = filter;
    this.focusedGridIdx = 0;
    this.emit("layout");
  }

  setLookdevLayout(mode: MediaLayoutMode): void {
    if (this.lookdevLayout === mode) return;
    this.lookdevLayout = mode;
    this.focusedGridIdx = 0;
    this.emit("layout");
  }

  setCastingLayout(mode: MediaLayoutMode): void {
    if (this.castingLayout === mode) return;
    this.castingLayout = mode;
    this.focusedGridIdx = 0;
    this.emit("layout");
  }

  selectCasting(index: number): void {
    const count = this.envelope?.project.cast?.length ?? 0;
    if (count === 0) return;
    this.selectedCastingIdx = ((index % count) + count) % count;
    this.emit("selection");
  }

  setDailiesLayout(mode: MediaLayoutMode): void {
    if (this.dailiesLayout === mode) return;
    this.dailiesLayout = mode;
    this.focusedGridIdx = 0;
    this.emit("layout");
  }

  selectScript(index: number): void {
    const count = this.envelope?.project.shots?.length ?? 0;
    if (count === 0) return;
    this.selectedScriptIdx = ((index % count) + count) % count;
    this.emit("selection");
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

  openLightbox(payload: LightboxPayload, gallery?: LightboxPayload[]): void {
    this.lightbox = payload;
    this.lightboxGallery = gallery && gallery.length > 0 ? gallery : [payload];
    const found = this.lightboxGallery.findIndex((g) => g.src === payload.src);
    this.lightboxIdx = found >= 0 ? found : 0;
    this.emit("lightbox");
  }

  stepLightbox(delta: -1 | 1): void {
    if (!this.lightbox || this.lightboxGallery.length <= 1) return;
    const len = this.lightboxGallery.length;
    this.lightboxIdx = (((this.lightboxIdx + delta) % len) + len) % len;
    this.lightbox = this.lightboxGallery[this.lightboxIdx];
    this.emit("lightbox");
  }

  closeLightbox(): void {
    if (!this.lightbox) return;
    this.lightbox = null;
    this.lightboxGallery = [];
    this.lightboxIdx = -1;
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
