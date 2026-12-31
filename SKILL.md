---
name: movie-maker
description: 为剧情短片、历史志怪片、产品发布片和多镜头视频提供全流程 AI 导演、分镜设计、视觉定调、样片拍摄、配音配乐、精剪混录与母版交付。原生支持「自动模式（一步出片）」与「半自动审片模式（轻量 Vite 动态 DI 审片室 · 五阶段影视工序实时同步 + 一键导出修改单）」，兼容 Google Flow（gflow-cli）与 Gemini API 双后端。
---

# Movie Maker · 从故事到可重剪的电影级短片

开工前先和用户对齐 **执行模式**、片长、画幅（`16:9` / `9:16`）、叙事形态（纯视听无对白 / 纯角色口型对白 / 角色+旁白混合 / 产品演示）与生成后端，把约定写进仓外项目目录的 `project.json` 与 `film.json`。

## 两种执行模式（必先确认）

| 模式 | 适用场景 | 推进方式 |
|---|---|---|
| **半自动审片模式（`semi-auto`，精细创作默认推荐）** | 精品短片、商业片、需要逐场把控角色/构图/表演/节奏 | 启动轻量 **Vite 动态 DI 审片室（`studio/`）**，严格按 **影视制片五大工序**推进；磁盘 `project.json` 或新素材一更新，浏览器即自动热刷新；用户逐镜审阅修改并点击 **「复制本阶段修改单」** 贴回对话，Agent 按修改单精准返工后再推进下一工序 |
| **自动模式（`auto`）** | 快速出样片、已有成熟分镜、用户明确要求一步到位 | Agent 自主推进剧作分镜 → 视觉定调目检 → 首镜试拍核算 → 分幕拍片与自动重抽 → 精剪混录 → 母版交付一次完成 |

完整审片室启动命令、热更新协议、修改单解析规则与 `project.json` 结构见 [双模式与动态 DI 审片控制台](references/workflow-modes.md)。

### 半自动模式 · 影视制片五大工序（轻量 Vite 动态站点）

```bash
# 首次安装轻量前端依赖（Bun 1.5+）
cd studio && bun install

# 启动动态 DI 审片控制台并在浏览器打开（修改 project.json 或增补素材自动热更新）
python3.11 -B scripts/review.py /path/to/<project> --open
```

1. **01 剧作与分镜（`#script` · `PRE-PROD // STORYBOARD`）**：全屏展示故事梗概、色彩脚本（Color Script）、声音架构与分镜头脚本，支持「分镜墙 / 表格式分镜单」切换与原地编辑；签核定稿后一键复制修改单。
2. **02 视觉定调（`#lookdev` · `ART // LOOKDEV`）**：先生成全部角色定妆三视图（含换装多状态派生）、空景美术概念图与高难关键帧锚点；在满屏三栏 DI 监看台配合 `2.39:1` 光学构图线与全屏灯箱逐张核验，仅重绘标为需修改的资产。
3. **03 每日样片（`#dailies` · `PROD // DAILIES`）**：先试拍第 1 镜验收并核算积分，再按幕（每幕 4–7 镜）串行拍摄；审片台内置比例光学时间轴连续串播（`Play Reel`）、侧栏实时对照第 02 阶段定妆母图，直接填写 `IN / OUT / XFADE` 剪点或标记退回重拍。
4. **04 精剪与混录（`#mixing` · `POST // FINE CUT & MIX`）**：合版真配乐（Lyria 4）、环境拟音与人声，满屏 24fps 精剪监看 + 无损分轨互斥独奏监听（`mix` / `score` / `foley`）+ 3:4 发行海报与 4×4 抽帧检视表复核。
5. **05 母版交付（`#mastering` · `DI // MASTERING`）**：锁定套底高清母版，核验分辨率、24fps 帧率、EBU R128 响度与制片台账，签核发行归档。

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

清单格式与示例见 [film.json 编排格式](references/manifest.md)。核心编排脚本仅依赖 Python 3.11+ 标准库与 `ffmpeg`/`ffprobe`（渲染书法封面需 Pillow；轻量动态 DI 审片室使用 Bun 1.5+ 与 Vite 6）：

```bash
python3.11 -B scripts/movie.py plan /path/to/film.json
python3.11 -B scripts/movie.py run /path/to/film.json
python3.11 -B scripts/movie.py run /path/to/film.json --generate
python3.11 -B scripts/review.py /path/to/project --open
python3.11 -B scripts/package.py qa-sheet movie.mp4 -o qa_sheet.jpg
python3.11 -B scripts/package.py cover movie.mp4 --at 35.0 --title "片名" --subtitle "副题" -o cover_3x4.jpg
```

- **双后端与模型支持**：
  - **Google Flow（`gflow-cli`）**：`Nano Banana 3`（`nano3`，最多 14 参考图）、`Nano Banana 2.1`、`Omni 1.2 Flash`（`omni-1.2-flash`，3–15s，支持 `r2v` 最多 7 参考图、`i2v` 首尾双帧插值 ≤10s、`extend` 与 `upscale`）、`Veo 3.1 Lite`（`veo-lite`，4/6/8s，最多 3 参考图）。严格串行执行并记录起止积分余额。
  - **Gemini API（`GEMINI_API_KEY`）**：内建零依赖 `scripts/gemini_media.py` 直连 `gemini-nano-banana-3`、`gemini-3.8-flash-tts`、`lyria-4`，也可通过 `--skills` 接入自定义本地图像/音频生成脚本。
- **可重剪与断点复用**：`film.build/history.json` 以请求参数与素材 SHA-256 追踪检查点；只改入出点、时长、音量、叠层或输出分辨率时自动复用已生成原片；中断恢复遇到 `reconcile` 先核实扣费与远端历史，确认重发时传 `--retry <job-id>`。
