import type { PhaseKey } from "./phases";

export interface PaletteSwatch {
  name: string;
  hex: string;
}

export interface IssueMeta {
  number?: string;
  date?: string;
  status?: string;
  tags?: string[];
}

export interface VoiceCastMember {
  id: string;
  character: string;
  role?: string;
  delivery_mode?: string;
  model?: string;
  voice?: string;
  style?: string;
  voice_lock?: string;
  avatar_asset?: string;
  avatar_src?: string;
  avatar_preview_src?: string;
  avatar_thumb_src?: string;
  sample_text?: string;
  sample_audio?: string;
  sample_audio_src?: string;
  audio_exists?: boolean;
  polyphone_checked?: boolean;
}

export interface ProjectModules {
  storyboard_keyframes?: boolean;
  lookdev?: boolean;
  voice_casting?: boolean;
  music_score?: boolean;
  theatrical_poster?: boolean;
  stems?: boolean;
}

export interface LookdevAsset {
  id: string;
  role?: string;
  model?: string;
  aspect?: string;
  file?: string;
  src?: string;
  preview_src?: string;
  thumb_src?: string;
  file_exists?: boolean;
  refs?: string[];
  prompt?: string;
}

export interface ShotRefPreview {
  id: string;
  src: string;
  thumb_src?: string;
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
  keyframe?: string;
  clip_src?: string;
  hd_src?: string;
  keyframe_src?: string;
  keyframe_preview_src?: string;
  keyframe_thumb_src?: string;
  trim_start?: number | string;
  trim_end?: number | string;
  xfade_after?: number | string;
}

export interface AudioStem {
  id: string;
  label?: string;
  file?: string;
  src?: string;
  preview_src?: string;
  thumb_src?: string;
  file_exists?: boolean;
}

export interface CutBundle {
  video?: string;
  cover?: string;
  qa_sheet?: string;
  video_src?: string;
  cover_src?: string;
  cover_preview_src?: string;
  qa_sheet_src?: string;
  qa_sheet_preview_src?: string;
  specs?: Record<string, string>;
  stems?: AudioStem[];
}

export interface DeliveryBundle {
  video?: string;
  cover?: string;
  qa_sheet?: string;
  video_src?: string;
  cover_src?: string;
  cover_preview_src?: string;
  qa_sheet_src?: string;
  qa_sheet_preview_src?: string;
  specs?: Record<string, string>;
  ledger?: Record<string, string>;
}

export interface FilmProject {
  schema_version?: string;
  id?: string;
  title?: string;
  english_title?: string;
  issue?: IssueMeta;
  mode?: string;
  logline?: string;
  intent?: string;
  duration_target?: string;
  aspect?: string;
  fps?: number;
  dialogue_mode?: string;
  continuity?: string;
  sound_design?: string;
  poster?: string;
  poster_src?: string;
  poster_thumb_src?: string;
  modules?: ProjectModules;
  models?: Record<string, string>;
  palette?: PaletteSwatch[];
  cast?: VoiceCastMember[];
  assets?: LookdevAsset[];
  shots?: ShotItem[];
  cut?: CutBundle;
  delivery?: DeliveryBundle;
}

export interface CatalogIssueSummary {
  id: string;
  dirName: string;
  issueNumber: string;
  date: string;
  status: string;
  tags: string[];
  title: string;
  englishTitle: string;
  logline: string;
  durationTarget: string;
  aspect: string;
  fps: number;
  dialogueMode: string;
  posterUrl: string;
  posterThumbUrl?: string;
  models: Record<string, string>;
  palette: PaletteSwatch[];
  specs: Record<string, string>;
  ledger: Record<string, string>;
  counts: {
    shots: number;
    keyframesReady: number;
    clipsReady: number;
    assets: number;
    assetsReady: number;
    cast: number;
    voicesReady: number;
    stemsReady: number;
  };
  availability: Record<PhaseKey, boolean>;
  updatedAt: number;
}

export interface CatalogEnvelope {
  libraryName: string;
  updatedAt: number;
  issues: CatalogIssueSummary[];
}

export interface ProjectEnvelope {
  issueId: string;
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

export type AppRoute = "lobby" | "film";
export type LobbyLayoutMode = "showcase" | "wall";
export type LobbyFilterMode = "all" | "mastered" | "in_progress";
export type ThemeMode = "dark" | "light";
export type ScriptLayoutMode = "console" | "wall" | "sheet";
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
  if (phase === "casting") {
    return (project.cast ?? []).map((c) => c.id);
  }
  const bundle =
    phase === "mastering" ? (project.delivery ?? project.cut) : project.cut;
  const ids: string[] = [];
  if (bundle?.video_src) ids.push("MASTER_VIDEO");
  if (phase === "mixing" && (project.cut?.stems?.length ?? 0) > 0)
    ids.push("AUDIO_STEMS");
  if (phase === "mastering" && bundle?.cover_src) ids.push("COVER_3X4");
  if (bundle?.qa_sheet_src) ids.push("QA_SHEET");
  return ids;
}
