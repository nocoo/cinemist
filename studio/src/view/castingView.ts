import { getDecisionOption } from "../model/phases";
import type { VoiceCastMember } from "../model/types";
import type { ScreeningRoomViewModel } from "../viewmodel/screeningRoomVM";
import { esc, ICONS, renderDecisionDock } from "./html";

function voiceBadge(vm: ScreeningRoomViewModel, id: string): string {
  const dec = vm.getDecision(id, "casting");
  const opt = getDecisionOption("casting", dec);
  if (!opt)
    return `<span class="rail-badge mono" data-rail-st="${esc(id)}">待审</span>`;
  return `<span class="rail-badge mono tone-${opt.tone}" data-rail-st="${esc(id)}">${esc(opt.code)}</span>`;
}

export function renderCastingInspectorInner(
  vm: ScreeningRoomViewModel,
  member: VoiceCastMember,
): string {
  const dec = vm.getDecision(member.id, "casting");
  return `<div class="inspector-stack" data-card="${esc(member.id)}" data-decision="${esc(dec)}">
    <div class="cell-head"><span>VOICE SLATE // 角色声线参数与试音编辑</span><code class="mono">${esc(String(member.delivery_mode || "TTS").toUpperCase())}</code></div>
    <div class="inspector-title-block">
      <div class="card-code">${esc(member.id)}</div>
      <h2 class="inspector-title">${esc(member.character)}</h2>
    </div>
    <div class="spec-pills">
      ${member.voice ? `<span class="spec-pill accent">VOICE: ${esc(member.voice)}</span>` : ""}
      ${member.model ? `<span class="spec-pill">${esc(member.model)}</span>` : ""}
      <span class="spec-pill">${member.polyphone_checked ? "多音字已排雷" : "待排雷"}</span>
    </div>
    <div class="field-row cols-2">
      <div class="field"><label>音色预设 (VOICE)</label><input class="mono" data-edit="${esc(member.id)}" data-field="voice" value="${esc(vm.getEdit(member.id, "voice", member.voice))}" /></div>
      <div class="field"><label>配音方式 (MODE)</label><input data-edit="${esc(member.id)}" data-field="delivery_mode" value="${esc(vm.getEdit(member.id, "delivery_mode", member.delivery_mode || "tts"))}" /></div>
    </div>
    <div class="field"><label>表演风格指令 (STYLE DIRECTION)</label><textarea rows="3" data-edit="${esc(member.id)}" data-field="style">${esc(vm.getEdit(member.id, "style", member.style))}</textarea></div>
    <div class="field"><label>跨镜声线锁词 (VOICE LOCK)</label><textarea rows="2" data-edit="${esc(member.id)}" data-field="voice_lock">${esc(vm.getEdit(member.id, "voice_lock", member.voice_lock))}</textarea></div>
    <div class="field"><label>试音台词稿 (SAMPLE LINE)</label><textarea rows="2" data-edit="${esc(member.id)}" data-field="sample_text">${esc(vm.getEdit(member.id, "sample_text", member.sample_text))}</textarea></div>
    <input class="note-box" data-note="${esc(member.id)}" value="${esc(vm.getNote(member.id, "casting"))}" placeholder="记录音区、语速、情感张力或换角建议..." />
    ${renderDecisionDock(vm, member.id, "casting")}
  </div>`;
}

export function renderCastingView(vm: ScreeningRoomViewModel): string {
  const project = vm.envelope?.project;
  const cast = project?.cast ?? [];
  if (cast.length === 0) {
    return `<div class="empty-panel reveal">
      <p style="margin:0 0 8px;color:var(--text);">本期为「${esc(project?.dialogue_mode || "无对白纯视听")}」项目，未启用角色配音模块。</p>
      <p class="mono muted" style="margin:0;">后续含对白/旁白的期数在 project.json 配置 cast[] 与 voices/*.wav 后即可在此进行角色声线试听与定角。</p>
    </div>`;
  }

  const readyAudio = cast.filter((c) => Boolean(c.sample_audio_src)).length;
  const toolbarHtml = `<div class="stage-toolbar">
    <div class="tool-group">
      <span class="cond tool-title">VOICE CASTING &amp; AUDITION // 角色音色设计 (${readyAudio}/${cast.length} 条试音样条)</span>
    </div>
    <div class="tool-group">
      <div class="seg-group" role="tablist" aria-label="选角视图">
        <button class="seg-btn${vm.castingLayout === "console" ? " active" : ""}" type="button" data-action="casting-layout" data-val="console">${ICONS.console} 音色试听台</button>
        <button class="seg-btn${vm.castingLayout === "wall" ? " active" : ""}" type="button" data-action="casting-layout" data-val="wall">${ICONS.grid} 声线对照墙</button>
      </div>
    </div>
  </div>`;

  if (vm.castingLayout === "wall") {
    const cards = cast
      .map((m, idx) => {
        const dec = vm.getDecision(m.id, "casting");
        return `<article class="shot-card corners" data-grid-card="${idx}" data-card="${esc(m.id)}" data-decision="${esc(dec)}">
          <div class="card-head">
            <div class="card-id-wrap">
              <span class="card-code">${esc(m.id)}</span>
              <span class="card-title">${esc(m.character)}</span>
            </div>
            <span class="card-tc mono">${esc(m.voice || "CUSTOM")} · ${esc(String(m.delivery_mode || "TTS").toUpperCase())}</span>
          </div>
          <div class="card-body">
            ${
              m.avatar_src
                ? `<div class="media-wrap"><img src="${esc(m.avatar_preview_src || m.avatar_src)}" alt="${esc(m.character)}" loading="lazy" decoding="async" data-action="lightbox" data-src="${esc(m.avatar_src)}" data-cap="${esc(m.character)} · 定妆形象" /></div>`
                : ""
            }
            <div class="audition-quote">「${esc(m.sample_text || "暂无试音台词")}」</div>
            <div class="stem-card" data-stem-card="${esc(m.id)}">
              <div class="stem-top">
                <span class="stem-label">${esc(m.role || m.character)}</span>
                <span class="eq-bars" aria-hidden="true"><i></i><i></i><i></i><i></i></span>
              </div>
              ${m.sample_audio_src ? `<audio src="${esc(m.sample_audio_src)}" controls preload="metadata" data-stem-audio="${esc(m.id)}"></audio>` : `<span class="mono muted">PENDING AUDITION WAV</span>`}
            </div>
            <input class="note-box" data-note="${esc(m.id)}" value="${esc(vm.getNote(m.id, "casting"))}" placeholder="声线调整或换角意见..." />
            ${renderDecisionDock(vm, m.id, "casting")}
          </div>
        </article>`;
      })
      .join("");
    return `<div class="phase-flow reveal">${toolbarHtml}<div class="fluid-grid cols-wall" data-grid-nav="true">${cards}</div></div>`;
  }

  const active = cast[vm.selectedCastingIdx] ?? cast[0];

  const railHtml = cast
    .map(
      (
        m,
        idx,
      ) => `<button class="rail-item${idx === vm.selectedCastingIdx ? " active" : ""}" type="button" data-action="select-casting" data-idx="${idx}" data-rail-id="${esc(m.id)}">
        ${m.avatar_thumb_src || m.avatar_src ? `<img class="rail-thumb" src="${esc(m.avatar_thumb_src || m.avatar_src)}" alt="" loading="lazy" decoding="async" />` : `<div class="rail-thumb empty mono" style="display:flex;align-items:center;justify-content:center;font-size:10px;color:var(--cyan);">VO</div>`}
        <div class="rail-info">
          <div class="rail-id">${esc(m.character)}</div>
          <div class="rail-sub">${esc(m.voice || "声线待定")} · ${esc(m.role || "")}</div>
        </div>
        ${voiceBadge(vm, m.id)}
      </button>`,
    )
    .join("");

  return `<div class="phase-console reveal">
    ${toolbarHtml}
    <div class="console-grid layout-3pane">
      <aside class="pane-rail">
        <div class="pane-head"><span>VOICE ROSTER // 角色声线表</span><code class="mono">${vm.selectedCastingIdx + 1}/${cast.length}</code></div>
        <div class="rail-scroll" id="castingRail">${railHtml}</div>
      </aside>
      <section class="pane-monitor casting-stage">
        <div class="monitor-top">
          <div class="card-id-wrap">
            <span class="card-code" id="castingHeroCode">${esc(active.id)}</span>
            <span class="monitor-title" id="castingHeroChar">${esc(active.character)}</span>
            <span class="card-tc mono" id="castingHeroMeta">${esc(active.voice || "")} · ${esc(active.model || "Gemini 3.8 Flash TTS")}</span>
          </div>
          <div class="tool-group">
            <button class="btn-mini" type="button" data-action="step-casting" data-delta="-1" title="快捷键 ↑">${ICONS.chevronUp} 上一角色</button>
            <button class="btn-mini" type="button" data-action="step-casting" data-delta="1" title="快捷键 ↓">${ICONS.chevronDown} 下一角色</button>
          </div>
        </div>
        <div class="casting-center" id="castingCenter">
          ${
            active.avatar_src
              ? `<div class="casting-portrait-frame">
                  <img src="${esc(active.avatar_preview_src || active.avatar_src)}" alt="${esc(active.character)}" decoding="async" data-action="lightbox" data-src="${esc(active.avatar_src)}" data-cap="${esc(active.character)} · 定妆参考" />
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
            ${
              project?.sound_design
                ? `<div class="slate-sub"><b>全片声音架构：</b>${esc(project.sound_design)}</div>`
                : ""
            }
          </div>
        </div>
      </section>
      <aside class="pane-inspector" id="castingInspector">
        ${renderCastingInspectorInner(vm, active)}
      </aside>
    </div>
  </div>`;
}
