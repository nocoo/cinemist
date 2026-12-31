---
name: movie-maker
description: 为剧情短片、历史志怪片、产品发布片和多镜头视频提供全流程 AI 导演、分镜设计、母图锁脸、视频拍摄、配音配乐、帧级剪辑与高清交付。原生支持「自动模式（一步出片）」与「半自动模式（5 关零依赖交互式 HTML 审片确认 + 一键复制修改反馈）」，兼容 Google Flow（gflow-cli）与 Gemini API 双后端。
---

# Movie Maker · 从故事到可重剪的电影级短片

开工前先和用户对齐 **执行模式**、片长、画幅（`16:9` / `9:16`）、叙事形态（纯视听无对白 / 纯角色口型对白 / 角色+旁白混合 / 产品演示）与生成后端，把约定写进仓外项目目录的 `project.json` 与 `film.json`。

## 两种执行模式（必先确认）

| 模式 | 适用场景 | 推进方式 |
|---|---|---|
| **半自动审片模式（`semi-auto`，精细创作默认推荐）** | 精品短片、商业片、需要逐场把控角色/构图/表演/节奏 | 严格按 **5 道交互式 HTML 审片关卡**推进；每完成一关调用 `scripts/review.py` 生成零依赖 HTML 工作台发给用户，用户逐镜审阅修改并点击 **「一键复制审阅反馈」** 贴回对话，Agent 按反馈精准修订后再进下一关 |
| **自动模式（`auto`）** | 快速出样片、已有成熟分镜、用户明确要求一步到位 | Agent 自主推进故事分镜 → 母图目检 → 首镜试拍核算 → 分幕拍片与自动重抽 → 配乐混音 → 1080p 成片 + 3:4 封面 + QA 联系表一次交付 |

完整关卡协议、HTML 反馈解析规则与 `project.json` 格式见 [双模式与五关 HTML 审片工作台](references/workflow-modes.md)。

### 半自动模式 5 道 HTML 审片关卡

```bash
python3.11 -B scripts/review.py storyboard <project>/project.json -o <project>/review/01_storyboard.html
python3.11 -B scripts/review.py keyframes  <project>/project.json -o <project>/review/02_keyframes.html
python3.11 -B scripts/review.py clips      <project>/project.json -o <project>/review/03_clips.html
python3.11 -B scripts/review.py cut        <project>/project.json -o <project>/review/04_roughcut.html
python3.11 -B scripts/review.py delivery   <project>/project.json -o <project>/review/05_delivery.html
```

1. **Stage 01 · 故事、剧本与分镜（`storyboard`）**：交付完整故事变化、色板锚点、角色/声线卡、配乐弧线与逐镜分镜表；用户在 HTML 内直接改时长、景别、运镜、画面、光影与音效后一键复制反馈。
2. **Stage 02 · 母图与分镜定妆图（`keyframes`）**：先生成全部角色三视图（含换装多状态派生）、空景锚点图与关键帧母图，放入 HTML 灯箱逐张放大审核；标出需重绘项后仅重画问题图。
3. **Stage 03 · 分镜动态样片（`clips`）**：先试拍第 1 镜验收并核算积分，再按幕（每幕 4–7 镜）串行拍摄并放入 HTML；支持顶部 **全片连续串播** 与逐镜播放、填写 `trim_start`/`trim_end` 与重抽意见，零返工浪费。
4. **Stage 04 · 精剪、配乐与包装总审（`cut`）**：合并真配乐（Lyria 4）、环境拟音与人声，输出粗剪/1080p 成片、独立无损分轨试听、3:4 封面与 QA 联系表供总审微调。
5. **Stage 05 · 高清母带与归档交付（`delivery`）**：锁定时间线完成高清升清、EBU R128 响度校验、零解码错误检查与归档交付台汇总。

## 导演、锁脸与声音核心铁律

1. **找出变化与因果**：写下片头与片尾人物的具体变化动作；每场给清时间、空间与因果证据。详见 [导演与分镜](references/direction.md)。
2. **母图锁脸 + 零脏参考 + 防魔幻漂移**：
   - 先用 `Nano Banana 3` 生成角色三视图（跨场换装基于首张脸做 `i2i` 多状态派生）和空景母图，绝不跳过母图直接文生视频。
   - 切场前清空上一镜参考图，只挂本镜在场角色与当前场景图。
   - 写实片全局锁词严禁混入 `supernatural` / 霓虹魔幻词，避免视频模型凭空画出彩色鬼气或发光特效。
3. **高难动态拆分（首尾帧锁字与尾帧接力）**：
   - 涉及精细写字（如昆虫写汉字、毛笔落款）或复杂形变时，拆成「起势段（`i2v`）+ 首尾帧锁形段（`--initial-frame` + `--end-frame`）+ 尾帧拉远接力段（`chain_from`）」，并用图像模型先锁定高可读性首尾帧。
   - 连续空间位移（如冲入回廊→举灯仰摇）使用 `chain_from` 抽前镜尾帧无缝接力，杜绝空间崩坏。
4. **声音与配乐铁律**：
   - 所有视频提示词末尾强制禁 BGM（`STRICTLY NO background music, NO singing`），只保留真实环境拟音；配乐由 **Lyria 4** 按情绪转折谱写整轨真音乐，对白/旁白由 **Gemini 3.8 Flash TTS** 或原生口型完成。
   - 中文原生口型剧本阶段物理规避高危多音字（`降/了/长/朝/重/行/燕/单`），哭喊句限 8–12 字防吞字；有对白时用台词时间窗精准闪避配乐，绝不被风雪海浪底噪误压。详见 [表演、配乐与声音剪辑](references/sound.md)。
5. **分层合成与高清交付**：UI、字幕、竖排名牌、碑文与封面保持独立图层，交付前核验帧数、24 fps、48 kHz 采样对齐与 `-14 LUFS` 响度。详见 [屏幕、封面与尾卡](references/screens-and-covers.md) 与 [精剪、高清与交付](references/post.md)。

## 编排器与工具链

清单格式与示例见 [film.json 编排格式](references/manifest.md)。所有核心脚本仅依赖 Python 3.11+ 标准库与 `ffmpeg`/`ffprobe`（渲染书法封面需 Pillow）：

```bash
python3.11 -B scripts/movie.py plan /path/to/film.json
python3.11 -B scripts/movie.py run /path/to/film.json
python3.11 -B scripts/movie.py run /path/to/film.json --generate
python3.11 -B scripts/package.py qa-sheet movie.mp4 -o qa_sheet.jpg
python3.11 -B scripts/package.py cover movie.mp4 --at 35.0 --title "片名" --subtitle "副题" -o cover_3x4.jpg
```

- **双后端与模型支持**：
  - **Google Flow（`gflow-cli`）**：`Nano Banana 3`（`nano3`，最多 14 参考图）、`Nano Banana 2.1`、`Omni 1.2 Flash`（`omni-1.2-flash`，3–15s，支持 `r2v` 最多 7 参考图、`i2v` 首尾双帧插值 ≤10s、`extend` 与 `upscale`）、`Veo 3.1 Lite`（`veo-lite`，4/6/8s，最多 3 参考图）。严格串行执行并记录起止积分余额。
  - **Gemini API（`GEMINI_API_KEY`）**：内建零依赖 `scripts/gemini_media.py` 直连 `gemini-nano-banana-3`、`gemini-3.8-flash-tts`、`lyria-4`，也可通过 `--skills` 接入自定义本地图像/音频生成脚本。
- **可重剪与断点复用**：`film.build/history.json` 以请求参数与素材 SHA-256 追踪检查点；只改入出点、时长、音量、叠层或输出分辨率时自动复用已生成原片；中断恢复遇到 `reconcile` 先核实扣费与远端历史，确认重发时传 `--retry <job-id>`。
