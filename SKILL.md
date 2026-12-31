---
name: movie-maker
description: 为剧情短片、历史志怪片、产品发布片和多镜头视频提供全流程 AI 导演、分镜关键帧、视觉定调、角色音色设计、样片拍摄、配音配乐、精剪混录、院线级海报与母版交付。开工主动提问引导用户选配模块，原生支持「自动模式」与「半自动六工序动态 DI 审片室（多期片目大厅 + 单 JSON 驱动）」，内置建档、校验与分阶段主动引导协议，兼容 Google Flow 与 Gemini API 双后端。
---

# Movie Maker · 从故事到可重剪的电影级短片

本技能是一套**主动引导、模块化选配、端到端可执行**的电影制片工作流。Agent 拿到用户的一句想法、剧本或分镜后，必须先**主动提问引导用户选配本期模块**，再按六大影视制片工序推进生成、自动质检，并在每个工序收尾时**主动引导用户审阅什么、怎么操作、下一步如何拍板**。

---

## 一、开工前主动提问：引导用户选配模块（Stage 00 · 必做）

当用户提出拍片需求但未指定全部模块时，**严禁替用户静默拍板**。优先调用宿主的多选题交互工具（如 `ask_question`，否则在对话中列出精简编号选项），一次性主动引导用户选择本期启用的模块（用户已在首句明确说明的项直接采用，不重复发问）：

1. **执行模式**：
   - `半自动六工序 DI 审片室（推荐）`：每道工序在动态审片室确认后再推进，零返工浪费；
   - `自动模式（一步出片）`：自主跑通全流程并自动重抽不合格单镜后统一交付。
2. **配音与音色模块（决定是否启用 03 角色音色设计）**：
   - `角色配音 + 旁白（推荐 · 启用 03 角色音色）`：为每位角色与旁白选配声线、试听 WAV 样条、排雷多音字；
   - `纯角色原生口型对白（启用 03 角色音色）`：锁定跨镜 `voice_lock` 与多音字排雷；
   - `仅旁白配音（启用 03 角色音色）`：设计主述者声线与节奏试听；
   - `无对白纯视听（跳过 03 角色音色）`：审片室自动标「免配」并从 02 平滑跳至 04。
3. **画幅与目标片长**：`16:9 横屏电影（60–90s，推荐）` / `9:16 竖屏短剧（60–90s）` / `自定义片长与画幅`。
4. **增强制作模块（可多选，默认全开）**：
   - `逐镜 16:9 分镜关键帧（01B，推荐）`
   - `Lyria 4 原创器乐配乐 + 48kHz 五分轨混录（推荐）`
   - `院线级 3:4 竖版关键帧海报（推荐）`
   - `4×4 全片 QA 抽帧联系表`
5. **生成后端与片库目录**：确认使用 `Google Flow + Gemini API` 还是纯 `Gemini API`，并确认多期片库目录（如 `films/`）；同时静默体检 `ffmpeg`、`ffprobe`、`bun`、`gflow` 与 `GEMINI_API_KEY`（缺项直接明说，不擅自换模型）。

选配完毕后立即建档并把所选模块写入 `project.json` 的 `modules{}`：

```bash
python3.11 -B scripts/init_issue.py /path/to/films \
  --slug <slug> --title "<片名>" --english-title "<ENGLISH TITLE>" \
  --duration "90s (1:30)" --aspect 16:9 --mode semi-auto \
  --dialogue-mode "角色配音 + 旁白"
```

---

## 二、六大影视制片工序与主动引导状态机（核心循环）

**半自动模式（`semi-auto`）铁律**：每推进完一道工序，Agent 必须按固定 4 步收尾——
1. 更新本期 `<issue>/project.json`（含对应 `issue.status`）；
2. 运行 `python3.11 -B scripts/validate_issue.py /path/to/films` 确认零结构/越界/媒体报错；
3. 确保 Vite 多期 DI 审片室在线（未启动则执行 `scripts/review.py /path/to/films --open`），给出直达当前工序的 URL；
4. **主动引导用户下一步**：简明汇报本步产出与质检结果、提示审片室快捷键（`↑/↓` 切镜或切角色、`←/→` 切工序或步进视频、`Space` 播停、`G` 辅助线、`F` 灯箱、`1–4` 签核 + 「复制本阶段修改单」），并明确给出**下一步选项**（A：贴修改单定向返工；B：确认放行进入下一工序及预计消耗）。

| 工序 | `issue.status` | Agent 必须完成的生成与质检动作 | 本步完成后必须如何主动引导用户 |
|---|---|---|---|
| **01A · 剧作与文字分镜** | `preprod` | 写出故事变化、色板锚点（`palette`）、**视觉中心核心道具物理规格锁（`hero_props[]`：写清尺寸/长宽高比例、材质造型与桌面固定摆位）**、声音与配乐蓝图、逐镜文字分镜（`shots[]`，含对白/旁白初稿与多音字排雷，暂不含 `keyframe`）；跑 `validate_issue.py`；打开 `#/film/<id>/script` | 「文字分镜已上线 `01 剧作分镜`。请核定每镜节奏、画面、核心道具规格与台词（右侧栏或分镜表可直接改写）。**下一步**：有修改请点「复制本阶段修改单」贴我；确认无误请回复 **『确认分镜，开始生成视觉定调与逐镜关键帧』**。」 |
| **01B + 02 · 视觉定调与逐镜 Keyframe** | `lookdev` | ① 生成角色三视图/多状态派生与空景锚点图至 `assets/`（`Nano Banana 3`）；② 若启用关键帧模块，基于已锁定的 `assets/` 为**每一镜单独构图**生成 16:9 高清分镜关键帧至 `keyframes/KF_SHOT_XX.*`（`GPT Image 1536×864` 或 `Nano Banana 3 i2i`），**每次切镜必须各自拥有独立 Keyframe，且凡含核心道具（如书桌、兵器、仪表台）必须原样带入其 `hero_props[].style_spec` 尺寸规格样式描述**；③ 逐张目检骨相/道具尺寸/服化/光影一致；④ 写入 `assets[]` 与 `shots[].keyframe`，跑 `validate_issue.py`（HMR 自动热更新） | 「定妆母图与逐镜 16:9 Keyframe 已热更新。请按 `↑/↓` 核对 `01 剧作分镜` 画面与 `02 视觉定调` 人物骨相及核心道具尺寸一致性（按 `F` 进灯箱 `←/→` 翻大图）。**下一步**：需重绘请贴修改单（仅重绘问题图）；全部定调满意请回复 **『定调通过，进入 03 角色音色设计』**（若本期为无对白片则回复 **『定调通过，试拍第 1 镜』**）。」 |
| **03 · 角色音色设计** *(含配音/对白/旁白期数必做)* | `casting` | ① 为每位出场角色与旁白设计声线卡（音色预设 `Sulafat / Puck / Kore / Charon / Leda / Gacrux`、表演风格 `style`、跨镜 `voice_lock`、试音代表句并完成中文多音字排雷）；② 用 `Gemini 3.8 Flash TTS`（`gemini_media.py speech`）为每位角色生成 48kHz/24kHz 试音样条写入 `voices/<ID>_audition.wav`，关联角色定妆 `avatar_asset`；③ 写入 `cast[]`，跑 `validate_issue.py` 并打开 `#/film/<id>/casting` | 「角色音色方案与试音样条已上线 `03 角色音色`。请按 `↑/↓` 切换角色、按 `Space` 试听 WAV 样条，也可切到「声线对照墙」横向对比音区层次，并可原地修改语气词或台词。**下一步**：需换声线或调语气请贴修改单；音色全部锁定请回复 **『音色锁定，进入 04 每日样片试拍第 1 镜』**。」 |
| **04 · 每日样片** | `dailies` | ① 查 `gflow credits` 记起始余额；② **先试拍 `SHOT_01` 验收**，核算单秒积分与总预算并向用户简报；确认正常后再按幕串行拍完其余镜头：**切换镜头必须从各自独立的 Keyframe 出发，严禁尝试拿上一镜尾帧去硬衔接新机位（极易错位穿帮）**；多参考 `r2v` 与提示词中完整保留核心道具尺寸样式描述，末尾禁 BGM，口型对白附已锁定的 `voice_lock`；③ 写入 `shots[].clip` 与剪点，跑 `validate_issue.py` | 「全部样片已热更新至 `04 每日样片`（附实际积分消耗）。请点 **『从第 1 镜连播』** 查节奏，用 `↑/↓` 切镜、`←/→` 步进 `1s`（`Shift+←/→` 逐帧 `1/24s`），对照右侧 Keyframe 与定妆母图核检。**下一步**：需重拍或调剪点请贴修改单；过检请回复 **『样片过检，开始配乐混录与院线海报』**。」 |
| **05 · 精剪混录与院线海报** | `mixing` | ① 按 03 锁定的角色声线生成全部正式配音/旁白 WAV；② 用 **Lyria 4** 生成原创器乐配乐并按台词时间窗精准闪避；③ 合版 24fps 精剪成片 + 导出 48kHz 无损分轨 `output/stems/{mix,dialogue,narration,score,foley}.wav`，验收 `-14 LUFS` 响度；④ `package.py qa-sheet` 出 4×4 抽帧表；⑤ **专门绘制院线级 3:4 竖版海报**（`1536×2048` 融合实拍角色/场景/意象 + 书法/电影字标与底部演职栏，存原图 `output/poster_3x4_master.png` 与发行版 `output/cover_3x4.jpg`，高清目检零错字）；⑥ 写入 `cut` 与 `poster`，跑 `validate_issue.py` | 「精剪合版、多轨分轨、院线级 3:4 海报与 4×4 抽帧表已上线 `05 精剪混录`。请通看全片、逐条独奏监听配音/配乐/拟音轨，并点击海报放大审版。**下一步**：需调剪点/混音/重绘海报请贴修改单；满意请回复 **『锁定精剪，完成母版交付』**。」 |
| **06 · 母版交付与归档** | `mastered` | ① 按需升清 1080p/4K 并运行 `ffmpeg -xerror` 零解码错误校验 + `ffprobe` 帧数/24fps/响度实测；② 补全 `delivery.specs` 与脱敏 `delivery.ledger`（零个人邮箱/账号/密钥），置 `issue.status = "mastered"`；③ 跑全库 `validate_issue.py /path/to/films` 全绿通过 | 「本期《片名》已全量质检通过并正式入库多期剧目放映厅（`#/` 大厅与 `06 母版交付` 随时可回看），附实测规格与积分总账。**下一步**：可随时在大厅点海报回看本片，需要局部重剪、手动发布上线（`scripts/publish_cf.py` 经 `cf` CLI 发布至 Cloudflare R2 + D1 + Workers）或开拍下一期直接告诉我。」 |

- **自动模式（`auto`）**：仍先完成 Stage 00 模块选配，随后自主串联 `01A → 01B+02 → 03（若启用配音）→ 04（仍须先试拍第 1 镜止损）→ 05 → 06` 并自动重抽不合格单镜；最终跑通 `validate_issue.py` 并打开放映厅引导用户复看。
- **处理用户修改单铁律**：严禁改动已签核项；仅针对标为修改/重绘/换声线/重拍的 ID 返工，更新后重跑 `validate_issue.py` 再主动引导下一步。

---

## 三、多期隔离目录与 `project.json` 关键字段

每一期必须独立存放，所有路径严格相对本期目录，绝不为每期单独手写 HTML：

```text
<films-library>/
├── 001-<slug>/
│   ├── project.json       # Schema v1.0 唯一事实源（含 modules{}、assets[]、cast[]、shots[]、cut、delivery）
│   ├── keyframes/         # 01B 逐镜 16:9 分镜关键帧（KF_SHOT_XX.*）
│   ├── assets/            # 02 视觉定调母图（角色三视图、场景、道具、首尾帧）
│   ├── voices/            # 03 角色音色试音样条 WAV（VOICE_<ID>_audition.wav）
│   ├── clips/             # 04 每日样片视频（SHOT_XX.mp4）
│   ├── audio/             # Lyria 4 配乐与正式配音母轨 WAV
│   ├── output/            # 成片 master.mp4、院线海报 poster_3x4_master.png & cover_3x4.jpg、qa_contact_sheet.jpg、stems/
│   └── production/        # film.json 编排清单、尾帧提取图与过程脚本
└── 002-<slug>/            # 与第 01 期完全隔离
```

完整 Schema v1.0 字段表（含 `cast[]` 与 `modules{}`）、状态枚举与修改单格式见 [多期规范与动态 DI 审片室](references/workflow-modes.md)。

---

## 四、深度执行参考手册（按需查阅）

1. **生成命令全集（怎么调模型与脚本）**：[全链路生成命令手册](references/generation-commands.md)（含环境体检、`init_issue.py`、Flow `t2i/i2i/i2v/r2v/双帧`、03 角色试音 WAV 生成、`gemini_media.py`、院线海报与 `ffprobe` 质检命令）。
2. **导演叙事、独立 Keyframe 切镜与核心道具规格锁**：[导演与分镜](references/direction.md)（人物变化、跨场换装 `i2i` 锁脸、零脏参考、防魔幻漂移、**切镜必用独立 Keyframe 禁尾帧硬拼**、**视觉中心核心道具尺寸规格样式强锁**）。
3. **角色声线、配乐与五分轨**：[表演、配乐与声音剪辑](references/sound.md)（Gemini 3.8 TTS 选角、中文高危多音字黑名单、跨镜 `VOICE LOCK`、视频禁 BGM、Lyria 4 与台词窗精准闪避）。
4. **编排清单与断点复用**：[film.json 编排格式](references/manifest.md)（`r2v`、`end_frame`、`chain_from` 与 SHA-256 增量重剪）。
5. **屏幕、院线海报、精剪与归档**：[屏幕、名牌、院线海报与尾卡](references/screens-and-covers.md) 与 [精剪、高清与交付](references/post.md)。
6. **Cloudflare R2 + D1 + Workers 手动发布（经 `cf` CLI）**：[Cloudflare 发布手册](references/cloudflare-publish.md) 与 `scripts/publish_cf.py`（自动按 `project.json` 区分 R2 重媒体、D1 多期元数据与 Worker SPA/API，排除本地过程文件；增量 SHA-256 同步；发布前强制 `--dry-run` 预演并经用户确认后再执行线上发布）。
