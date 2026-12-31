import type { PhaseKey } from "./phases";

export interface PaletteSwatch {
  name: string;
  hex: string;
}

export interface LookdevAsset {
  id: string;
  role?: string;
  model?: string;
  aspect?: string;
  file?: string;
  src?: string;
  file_exists?: boolean;
  refs?: string[];
  prompt?: string;
}

export interface ShotRefPreview {
  id: string;
  src: string;
}

export interface ShotItem {
  id: string;
  scene?: string;
  timecode?: string;
  duration?: number | string;
  mode?: string;
  shot_size?: string;
  camera?: string;
  action?: string;
  lighting?: string;
  audio?: string;
  refs?: string[];
  ref_previews?: ShotRefPreview[];
  clip?: string;
  hd_clip?: string;
  clip_src?: string;
  hd_src?: string;
  keyframe_src?: string;
  trim_start?: number | string;
  trim_end?: number | string;
  xfade_after?: number | string;
}

export interface AudioStem {
  id: string;
  label?: string;
  file?: string;
  src?: string;
  file_exists?: boolean;
}

export interface CutBundle {
  video?: string;
  cover?: string;
  qa_sheet?: string;
  video_src?: string;
  cover_src?: string;
  qa_sheet_src?: string;
  specs?: Record<string, string>;
  stems?: AudioStem[];
}

export interface DeliveryBundle {
  video?: string;
  cover?: string;
  qa_sheet?: string;
  video_src?: string;
  cover_src?: string;
  qa_sheet_src?: string;
  specs?: Record<string, string>;
  ledger?: Record<string, string>;
}

export interface FilmProject {
  id?: string;
  title?: string;
  mode?: string;
  logline?: string;
  intent?: string;
  duration_target?: string;
  aspect?: string;
  dialogue_mode?: string;
  continuity?: string;
  sound_design?: string;
  models?: Record<string, string>;
  palette?: PaletteSwatch[];
  assets?: LookdevAsset[];
  shots?: ShotItem[];
  cut?: CutBundle;
  delivery?: DeliveryBundle;
}

export interface ProjectEnvelope {
  projectDirName: string;
  updatedAt: number;
  availability: Record<PhaseKey, boolean>;
  project: FilmProject;
}

export interface ItemReviewState {
  decision: string;
  note: string;
}

export interface PhaseReviewState {
  items: Record<string, ItemReviewState>;
  edits: Record<string, Record<string, string>>;
  directorNote: string;
}

export type ThemeMode = "dark" | "light";
export type ScriptLayoutMode = "grid" | "sheet";
export type ScriptFilterMode = "all" | "pending" | "approved" | "flagged";
export type MediaLayoutMode = "console" | "wall";
export type SyncState = "loading" | "live" | "updated" | "error";

export function getTrackedIds(phase: PhaseKey, project: FilmProject): string[] {
  if (phase === "script" || phase === "dailies") {
    return (project.shots ?? []).map((s) => s.id);
  }
  if (phase === "lookdev") {
    return (project.assets ?? []).map((a) => a.id);
  }
  const bundle =
    phase === "mastering" ? (project.delivery ?? project.cut) : project.cut;
  const ids: string[] = [];
  if (bundle?.video_src) ids.push("MASTER_VIDEO");
  if (phase === "mixing" && (project.cut?.stems?.length ?? 0) > 0)
    ids.push("AUDIO_STEMS");
  if (bundle?.cover_src) ids.push("COVER_3X4");
  if (bundle?.qa_sheet_src) ids.push("QA_SHEET");
  return ids;
}
