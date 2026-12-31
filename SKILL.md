---
name: movie-maker
description: 为剧情短片、历史志怪片、产品发布片和多镜头视频提供全流程 AI 导演、分镜设计、视觉定调、样片拍摄、配音配乐、精剪混录、院线级海报与母版交付。原生支持「自动模式」与「半自动审片模式（多期片目大厅 + 轻量 Vite 动态 DI 审片室，仅凭单期独立 project.json 动态渲染）」，内置 JSON 与媒体完整性校验脚本，兼容 Google Flow 与 Gemini API 双后端。
---

# Movie Maker · 从故事到可重剪的电影级短片

开工前先和用户对齐 **执行模式**、片长、画幅（`16:9` / `9:16`）、叙事形态（纯视听无对白 / 纯角色口型对白 / 角色+旁白混合 / 产品演示）与生成后端，为本期创建**完全独立、自包含**的期数目录，并把所有约定写入该期唯一的 `project.json`。

## 两种执行模式（必先确认）

| 模式 | 适用场景 | 推进方式 |
|---|---|---|
| **半自动审片模式（`semi-auto`，精细创作默认推荐）** | 精品短片、商业片、需要逐场把控角色/构图/表演/节奏 | 启动轻量 **Vite 多期片目大厅与 DI 审片室（`studio/`）**，仅凭每期独立的 `project.json` 与私有素材动态渲染全部界面（绝不为每期单独手写 HTML）；磁盘更新即 HMR 热刷新；用户按影视五大工序审阅并点击 **「复制本阶段修改单」** 贴回对话，Agent 按修改单精准返工后再推进下一工序 |
| **自动模式（`auto`）** | 快速出样片、已有成熟分镜、用户明确要求一步到位 | Agent 自主推进剧作分镜 → 视觉定调目检 → 首镜试拍核算 → 分幕拍片与自动重抽 → 精剪混录 → 院线级海报与母版交付，最后跑校验脚本并入库放映厅 |

---

## 多期片库与单期隔离规范（铁律）

每一期短片必须拥有**完全独立的目录**，所有路径严格相对本期目录，禁止跨期引用或写入本机绝对路径，确保任意增删某期都不会破坏其余期数：

```text
<films-library>/                  # 多期片库根目录（如 films/）
├── 001-<slug>/                   # 第 01 期（完全自包含）
│   ├── project.json              # 本期唯一数据源（Schema v1.0，站点只读此 JSON 即可渲染整期）
│   ├── keyframes/                # 01B 分镜关键帧：文字分镜确认后逐镜生成的 16:9 Keyframe 图
│   ├── assets/                   # 02 视觉定调：角色三视图、场景母图与关键帧锚点
│   ├── clips/                    # 03 每日样片：逐镜动态视频
│   ├── audio/                    # 配乐与配音原始母轨（WAV）
│   ├── output/                   # 04/05 交付物：1080p24 成片、院线级 3:4 海报、4×4 QA 表、stems/
│   └── production/               # 编排清单（film.json）、构建脚本等过程档案
└── 002-<slug>/                   # 第 02 期（与第 01 期完全隔离）
    └── project.json
```

### 生成新的一期必须写齐的关键信息（`project.json` Schema v1.0）

新建一期时，必须在 `<issue>/project.json` 中完整填写下列关键字段（完整模板与字段定义见 [多期规范与动态 DI 审片室](references/workflow-modes.md)）：

| 必填块 | 关键字段 | 用途 |
|---|---|---|
| **期数与身份** | `schema_version: "1.0"`, `id`（小写 slug）, `title`, `english_title`, `issue: { number, date, status, tags }` | 驱动外层「剧目放映厅」期号排序、日期展示、状态徽章与检索 |
| **叙事与技术锚点** | `logline`, `duration_target`, `aspect`, `fps`, `dialogue_mode`, `continuity`, `sound_design`, `models` | 驱动大厅技术规格矩阵与 01 剧作分镜制片档案 |
| **色彩脚本** | `palette: [{ name, hex }]`（严格 `#RRGGBB`） | 驱动大厅色带、监看室色彩锚点与全局提示词统一 |
| **院线级竖版海报** | `poster: "output/cover_3x4.jpg"`（同时写入 `cut.cover` / `delivery.cover`） | 驱动大厅 3:4 海报展映与点击进入入口；**必须按院线级关键帧海报标准专门设计生成**（3:4 竖版 `1536×2048` 起，融汇真实角色与核心意象、书法/排版级片名与底部演职栏），严禁只截单帧叠廉价文字 |
| **视觉定调资产** | `assets: [{ id, role, model, aspect, file, refs, prompt }]` | 驱动 02 视觉定调监看台及 03 每日样片母图对照；`id` 唯一 |
| **逐镜分镜与关键帧** | `shots: [{ id, scene, timecode, duration, mode, shot_size, camera, action, lighting, audio, keyframe, refs, clip, trim_start, trim_end, xfade_after }]` | 先写文字分镜给用户确认（`01A`），确认后再逐镜生图写入 `keyframe`（`01B`，如 `keyframes/KF_SHOT_01.png`）；已完成期数在 01 剧作与分镜同屏展示「脚本 + Keyframe 关键帧图」；`refs` 必须命中 `assets[].id` |
| **精剪混录与母版** | `cut: { video, cover, qa_sheet, specs, stems }`, `delivery: { video, cover, qa_sheet, specs, ledger }` | 驱动 04 多轨互斥独奏监听、05 母版质检与大厅台账展示 |

### 强制校验与审片室启动（每更新 `project.json` 或新素材后必跑）

```bash
# 1. 校验单期或整个多期片库（检查 JSON Schema、跨引用、目录隔离、媒体存在与 ffprobe 规格、隐私扫描）
python3.11 -B scripts/validate_issue.py /path/to/<films-library>
python3.11 -B scripts/validate_issue.py /path/to/<films-library>/001-<slug> --json

# 2. 首次安装轻量前端依赖（Bun 1.5+）
cd studio && bun install && cd ..

# 3. 启动多期剧目放映厅 + DI 审片室并打开浏览器（新增期数或改素材自动 HMR 热更新）
python3.11 -B scripts/review.py /path/to/<films-library> --open
```

- **外层大厅（`#/`）**：以 3:4 院线海报展示所有期数、制片日期、技术规格、色板与台账；点击海报或工序快捷入口直接进入该期的统一 DI 审片室。
- **单期五大影视制片工序（`#/film/<id>/<phase>`）**：
  1. **01 剧作与分镜（`script` · `PRE-PROD // STORYBOARD`）**：分两步推进——先交付文字分镜表（`01A`）供导演逐镜修订确认，确认后再逐镜生图生成 16:9 分镜关键帧（`01B`，`keyframes/KF_SHOT_XX.*`）；已生成的期数在「图文分镜墙 / 分镜表」中同时展示文字脚本与关键帧大图。
  2. **02 视觉定调（`lookdev` · `ART // LOOKDEV`）**：满屏三栏 DI 监看台、`2.39:1` 光学辅助线、全屏灯箱与图墙全览。
  3. **03 每日样片（`dailies` · `PROD // DAILIES`）**：比例光学时间轴连续串播、侧栏对照第 02 阶段定妆母图与 `IN / OUT / XFADE` 剪点微调。
  4. **04 精剪与混录（`mixing` · `POST // FINE CUT & MIX`）**：24fps 精剪合版监看、无损音频分轨互斥独奏监听（`mix / score / foley`）与海报/抽帧复核。
  5. **05 母版交付（`mastering` · `DI // MASTERING`）**：套底母版终审、广播级 EBU R128 响度与帧率质检、制片台账与发行海报归档。

## 导演、锁脸与声音核心铁律

1. **找出变化与因果**：写下片头与片尾人物的具体变化动作；每场给清时间、空间与因果证据。详见 [导演与分镜](references/direction.md)。
2. **母图锁脸 + 零脏参考 + 防魔幻漂移**：
   - 先用 `Nano Banana 3` 生成角色三视图（跨场换装基于首张脸做 `i2i` 多状态派生）和空景母图，绝不跳过母图直接文生视频。
   - 切场前清空上一镜参考图，只挂本镜在场角色与当前场景图。
   - 写实片全局锁词严禁混入 `supernatural` / 霓虹魔幻词，避免视频模型凭空画出彩色鬼气或发光特效。
3. **高难动态拆分（首尾帧锁字与尾帧接力）**：
   - 涉及精细写字（如昆虫写汉字、毛笔落款）或复杂形变时，拆成「起势段（`i2v`）+ 首尾帧锁形段（`--initial-frame` + `--end-frame`）+ 尾帧拉远接力段（`chain_from`）」，并用图像模型先锁定高可读性首尾帧。
   - 连续空间位移使用 `chain_from` 抽前镜尾帧无缝接力，杜绝空间崩坏。
4. **声音与配乐铁律**：
   - 所有视频提示词末尾强制禁 BGM（`STRICTLY NO background music, NO singing`），只保留真实环境拟音；配乐由 **Lyria 4** 谱写整轨真音乐，对白/旁白由 **Gemini 3.8 Flash TTS** 或原生口型完成。
   - 中文原生口型剧本阶段物理规避高危多音字（`降/了/长/朝/重/行/燕/单`），哭喊句限 8–12 字防吞字；有对白时用台词时间窗精准闪避配乐。详见 [表演、配乐与声音剪辑](references/sound.md)。
5. **院线级海报、分层合成与高清交付**：竖版海报须按院线级关键帧美术海报专门绘制（保留原图 PNG 并导出 `1200×1600` 发行版 JPEG）；UI、字幕、碑文保持独立图层；交付前用 `validate_issue.py` 与 `ffprobe` 核验帧数、24 fps、48 kHz 采样对齐与 `-14 LUFS` 响度。详见 [屏幕、封面与尾卡](references/screens-and-covers.md) 与 [精剪、高清与交付](references/post.md)。

## 编排器与工具链

清单格式与示例见 [film.json 编排格式](references/manifest.md)。核心编排与校验脚本仅依赖 Python 3.11+ 标准库与 `ffmpeg`/`ffprobe`（动态放映厅使用 Bun 1.5+ 与 Vite 6）：

```bash
python3.11 -B scripts/validate_issue.py /path/to/<films-library>
python3.11 -B scripts/review.py /path/to/<films-library> --open
python3.11 -B scripts/movie.py plan /path/to/film.json
python3.11 -B scripts/movie.py run  /path/to/film.json --generate
python3.11 -B scripts/package.py qa-sheet movie.mp4 -o output/qa_contact_sheet.jpg
```
