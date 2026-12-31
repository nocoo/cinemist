import {
  getDecisionOption,
  getPrimaryApproveValue,
  PHASE_MAP,
  PHASES,
  type PhaseKey,
} from "./phases";
import {
  getTrackedIds,
  type FilmProject,
  type PhaseReviewState,
  type ThemeMode,
} from "./types";

const PREFIX = "movie-maker-studio-v3";

function emptyPhaseState(): PhaseReviewState {
  return { items: {}, edits: {}, directorNote: "" };
}

export class ReviewStore {
  private readonly projectKey: string;

  constructor(project: FilmProject) {
    this.projectKey = project.id || project.title || "film";
  }

  private storageKey(phase: PhaseKey): string {
    return `${PREFIX}:${this.projectKey}:${phase}`;
  }

  load(phase: PhaseKey): PhaseReviewState {
    try {
      const raw = localStorage.getItem(this.storageKey(phase));
      if (!raw) return emptyPhaseState();
      const parsed = JSON.parse(raw) as Partial<PhaseReviewState>;
      return {
        items: parsed.items ?? {},
        edits: parsed.edits ?? {},
        directorNote: parsed.directorNote ?? "",
      };
    } catch {
      return emptyPhaseState();
    }
  }

  save(phase: PhaseKey, state: PhaseReviewState): void {
    try {
      localStorage.setItem(this.storageKey(phase), JSON.stringify(state));
    } catch {
      // Ignore storage quota issues in restricted browser contexts.
    }
  }

  static loadTheme(): ThemeMode {
    try {
      const raw = localStorage.getItem(`${PREFIX}:theme`);
      return raw === "light" ? "light" : "dark";
    } catch {
      return "dark";
    }
  }

  static saveTheme(theme: ThemeMode): void {
    try {
      localStorage.setItem(`${PREFIX}:theme`, theme);
    } catch {
      // Ignore storage errors.
    }
  }

  formatPhaseMarkdown(
    phase: PhaseKey,
    project: FilmProject,
    state?: PhaseReviewState,
  ): string {
    const def = PHASE_MAP[phase];
    const st = state ?? this.load(phase);
    const ids = getTrackedIds(phase, project);
    const okVal = getPrimaryApproveValue(phase);

    const approved: string[] = [];
    const flagged: string[] = [];
    const pending: string[] = [];

    for (const id of ids) {
      const entry = st.items[id];
      const edits = st.edits[id] ?? {};
      const editedEntries = Object.entries(edits).filter(
        ([, val]) => val.trim() !== "",
      );
      const hasNote = Boolean(entry?.note?.trim());
      const dec = entry?.decision ?? "";

      if (dec === okVal && !hasNote && editedEntries.length === 0) {
        approved.push(id);
      } else if (dec || hasNote || editedEntries.length > 0) {
        const opt = getDecisionOption(phase, dec);
        const tag = opt ? `${opt.label} (${opt.code})` : "批注修改";
        const lines = [`- **${id}** [${tag}]`];
        if (hasNote) lines.push(`  意见：${entry.note.trim()}`);
        for (const [field, val] of editedEntries) {
          lines.push(`  修改 \`${field}\`：${val.trim()}`);
        }
        flagged.push(lines.join("\n"));
      } else {
        pending.push(id);
      }
    }

    const out = [
      `# 审片修改单 · 《${project.title || "未命名影片"}》 · ${def.index} ${def.title} (${def.code})`,
      "",
    ];
    if (approved.length > 0) {
      out.push(`## 签核通过（${approved.length} 项）`, approved.join(", "), "");
    }
    if (flagged.length > 0) {
      out.push(`## 需修订与返工（${flagged.length} 项）`, ...flagged, "");
    }
    if (pending.length > 0) {
      out.push(`## 待审项（${pending.length} 项）`, pending.join(", "), "");
    }
    if (st.directorNote.trim()) {
      out.push("## 导演审片总批注", st.directorNote.trim(), "");
    }
    return out.join("\n").trim();
  }

  formatFullMarkdown(project: FilmProject): string {
    const sections: string[] = [
      `# 全流程审片总单 · 《${project.title || "未命名影片"}》`,
      "",
    ];
    let hasContent = false;
    for (const def of PHASES) {
      const st = this.load(def.key);
      const touched =
        Object.values(st.items).some((x) =>
          Boolean(x.decision || x.note.trim()),
        ) ||
        Object.keys(st.edits).length > 0 ||
        Boolean(st.directorNote.trim());
      if (!touched) continue;
      hasContent = true;
      sections.push(
        this.formatPhaseMarkdown(def.key, project, st),
        "",
        "---",
        "",
      );
    }
    if (!hasContent) {
      return `# 全流程审片总单 · 《${project.title || "未命名影片"}》\n\n当前尚未产生审片签核或修改批注。`;
    }
    return sections.join("\n").trim();
  }
}
