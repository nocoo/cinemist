import { PHASE_MAP, type PhaseKey } from "../model/phases";
import type { ScreeningRoomViewModel } from "../viewmodel/screeningRoomVM";

export function esc(value: unknown): string {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => {
    switch (ch) {
      case "&":
        return "&amp;";
      case "<":
        return "&lt;";
      case ">":
        return "&gt;";
      case '"':
        return "&quot;";
      default:
        return "&#39;";
    }
  });
}

export function fmtTimecode(seconds: number): string {
  const s = Math.max(0, Number.isFinite(seconds) ? seconds : 0);
  const mm = String(Math.floor(s / 60)).padStart(2, "0");
  const ss = String(Math.floor(s % 60)).padStart(2, "0");
  const ff = String(Math.floor((s % 1) * 24)).padStart(2, "0");
  return `00:${mm}:${ss}:${ff}`;
}

export function renderOpticalGuide(on: boolean): string {
  return `<div class="optical-guide${on ? " on" : ""}" data-optical-guide aria-hidden="true">
    <div class="g-thirds"></div>
    <div class="g-scope"></div>
    <div class="g-cross"></div>
    <span class="g-label mono">2.39:1 SCOPE // 3×3 GRID</span>
  </div>`;
}

export function renderDecisionDock(
  vm: ScreeningRoomViewModel,
  id: string,
  phase: PhaseKey = vm.activePhase,
): string {
  const cur = vm.getDecision(id, phase);
  const options = PHASE_MAP[phase].decisions;
  return `<div class="dec-dock" data-dock-for="${esc(id)}">${options
    .map(
      (opt) =>
        `<button class="dec-btn${cur === opt.value ? " active" : ""}" type="button" data-action="decide" data-id="${esc(id)}" data-phase="${esc(phase)}" data-val="${esc(opt.value)}" data-tone="${opt.tone}">${esc(opt.label)}</button>`,
    )
    .join("")}</div>`;
}

export const ICONS = {
  chevronLeft: `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3.2L5.2 8 10 12.8"/></svg>`,
  chevronRight: `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3.2L10.8 8 6 12.8"/></svg>`,
  chevronUp: `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.2 10L8 5.2 12.8 10"/></svg>`,
  chevronDown: `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.2 6L8 10.8 12.8 6"/></svg>`,
  check: `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2.5 8.5l3.5 3.5 7.5-8"/></svg>`,
  copy: `<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="4" width="8.5" height="9"/><path d="M5.5 4V2.5h8v9H11.5"/></svg>`,
  exportDoc: `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5 3H3v10h10v-2M7 2h7v7M7 9l7-7"/></svg>`,
  grid: `<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="2" y="2" width="5" height="5"/><rect x="9" y="2" width="5" height="5"/><rect x="2" y="9" width="5" height="5"/><rect x="9" y="9" width="5" height="5"/></svg>`,
  sheet: `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 3.5h12M2 8h12M2 12.5h12"/></svg>`,
  console: `<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="1.5" y="2.5" width="9" height="11"/><rect x="11.5" y="2.5" width="3" height="11"/></svg>`,
  frameGuide: `<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="1.5" y="3" width="13" height="10"/><path d="M1.5 5.5h13M1.5 10.5h13"/></svg>`,
  expand: `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 6V2h4M14 6V2h-4M2 10v4h4M14 10v4h-4"/></svg>`,
  play: `<svg viewBox="0 0 16 16" aria-hidden="true"><polygon points="4,2.5 13,8 4,13.5"/></svg>`,
  refresh: `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M13.5 8a5.5 5.5 0 1 1-1.6-3.9M13.5 2.5v2.8h-2.8"/></svg>`,
  note: `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 2.5h10v11H3zM5.5 6h5M5.5 9h5M5.5 12h3"/></svg>`,
  sunMoon: `<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="4.5"/><path d="M8 3.5v9"/></svg>`,
};
