export type PhaseKey =
  "script" | "lookdev" | "casting" | "dailies" | "mixing" | "mastering";

export type DecisionTone = "ok" | "warn" | "bad" | "info";

export interface DecisionOption {
  value: string;
  label: string;
  code: string;
  tone: DecisionTone;
}

export interface PhaseDefinition {
  key: PhaseKey;
  index: string;
  code: string;
  shortLabel: string;
  title: string;
  subtitle: string;
  decisions: DecisionOption[];
}

export const PHASES: readonly PhaseDefinition[] = [
  {
    key: "script",
    index: "01",
    code: "PRE-PROD // STORYBOARD",
    shortLabel: "剧作分镜",
    title: "剧作与分镜关键帧",
    subtitle:
      "先核定文字分镜，确认后逐镜生成 16:9 Keyframe 关键帧 · 图文对照修订并定稿",
    decisions: [
      { value: "lock", label: "定稿", code: "LOCK", tone: "ok" },
      { value: "revise", label: "修改脚本", code: "REVISE", tone: "warn" },
      { value: "omit", label: "删减镜头", code: "OMIT", tone: "bad" },
      { value: "hold", label: "待议", code: "HOLD", tone: "info" },
    ],
  },
  {
    key: "lookdev",
    index: "02",
    code: "ART // LOOKDEV",
    shortLabel: "视觉定调",
    title: "视觉定调与美术定妆",
    subtitle:
      "DI 监看台核验角色三视图、场景概念与关键帧锚点 · 支持 2.39:1 光学构图线与灯箱检视",
    decisions: [
      { value: "approve", label: "定妆通过", code: "APPROVE", tone: "ok" },
      { value: "retouch", label: "局部精修", code: "RETOUCH", tone: "warn" },
      { value: "reframe", label: "重定构图", code: "REFRAME", tone: "bad" },
      { value: "hold", label: "待定", code: "HOLD", tone: "info" },
    ],
  },
  {
    key: "casting",
    index: "03",
    code: "AUDIO // VOICE CASTING",
    shortLabel: "角色音色",
    title: "角色音色与配音试听",
    subtitle:
      "为每位角色与旁白选定声线、试听 WAV 样条、核查多音字排雷并锁定跨镜表演风格词",
    decisions: [
      { value: "lock_voice", label: "定角锁定", code: "LOCK", tone: "ok" },
      { value: "retune", label: "微调语气", code: "RETUNE", tone: "warn" },
      { value: "recast", label: "更换声线", code: "RECAST", tone: "bad" },
      { value: "hold", label: "待定", code: "HOLD", tone: "info" },
    ],
  },
  {
    key: "dailies",
    index: "04",
    code: "PROD // DAILIES",
    shortLabel: "每日样片",
    title: "每日样片审片室",
    subtitle:
      "比例时间轴连续串播 · 对照 Keyframe 与定妆母图核检表演动态，微调入出点或退回重拍",
    decisions: [
      { value: "print", label: "样片过检", code: "PRINT", tone: "ok" },
      { value: "retrim", label: "微调剪点", code: "RETRIM", tone: "info" },
      { value: "retake", label: "退回重拍", code: "RETAKE", tone: "bad" },
      { value: "foley", label: "修正拟音", code: "FOLEY", tone: "warn" },
    ],
  },
  {
    key: "mixing",
    index: "05",
    code: "POST // FINE CUT & MIX",
    shortLabel: "精剪混录",
    title: "精剪合版与多轨混录",
    subtitle:
      "24fps 精剪成片监看、无损音频分轨互斥独奏监听（Mix / Dialogue / Score / Foley）与 4×4 抽帧检视",
    decisions: [
      { value: "lock_cut", label: "锁定精剪", code: "LOCK", tone: "ok" },
      { value: "recut", label: "调整剪辑", code: "RECUT", tone: "warn" },
      { value: "remix", label: "重混音轨", code: "REMIX", tone: "info" },
      { value: "repack", label: "重制物料", code: "REPACK", tone: "bad" },
    ],
  },
  {
    key: "mastering",
    index: "06",
    code: "DI // MASTERING",
    shortLabel: "母版交付",
    title: "套底母版与发行交付",
    subtitle:
      "高清成片终审、3:4 院线级发行海报审版、广播级 EBU R128 响度与帧率质检及制片台账归档",
    decisions: [
      { value: "signoff", label: "签核发行", code: "SIGN-OFF", tone: "ok" },
      { value: "rework", label: "退回修订", code: "REWORK", tone: "warn" },
    ],
  },
] as const;

export const PHASE_MAP: Record<PhaseKey, PhaseDefinition> = Object.fromEntries(
  PHASES.map((phase) => [phase.key, phase]),
) as Record<PhaseKey, PhaseDefinition>;

export function isPhaseKey(value: string): value is PhaseKey {
  return value in PHASE_MAP;
}

export function getPhaseIndex(key: PhaseKey): number {
  return PHASES.findIndex((p) => p.key === key);
}

export function getPrimaryApproveValue(key: PhaseKey): string {
  return PHASE_MAP[key].decisions[0].value;
}

export function getDecisionOption(
  phase: PhaseKey,
  value: string,
): DecisionOption | undefined {
  return PHASE_MAP[phase].decisions.find((d) => d.value === value);
}
