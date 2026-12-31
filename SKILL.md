---
name: movie-maker
description: 为剧情短片、历史志怪片、产品发布片和多镜头视频提供全流程 AI 导演、分镜设计、视觉定调、逐镜关键帧、样片拍摄、配音配乐、精剪混录、院线级海报与母版交付。原生支持「自动模式」与「半自动审片模式（多期片目大厅 + 轻量 Vite 动态 DI 审片室，仅凭单期独立 project.json 动态渲染）」，内置建档脚本、JSON/媒体校验脚本与分阶段主动引导协议，兼容 Google Flow 与 Gemini API 双后端。
---

# Movie Maker · 从故事到可重剪的电影级短片

本技能是一套**可独立端到端执行的电影制片工作流**。Agent 拿到用户的一句想法、完整剧本或已有分镜后，必须按下面的**状态机**推进生成、自动质检，并在每个阶段收尾时**主动引导用户审阅什么、怎么操作、以及下一步该如何拍板**——绝不把用户丢在半路。

---

## 一、开工前必对齐（Stage 00 · 立项建档）

若用户的首条指令尚未明确下列关键决策，**先用极简问题一次性确认**（已明确项直接采用，不重复发问）：

1. **执行模式**：默认推荐 **`semi-auto`（半自动审片模式，每步在动态 DI 审片室确认后推进）**；若用户说「直接拍完 / 一步到位」则走 **`auto`（自动模式）**。
2. **核心规格**：目标片长（如 `60s` / `90s`）、画幅（`16:9` 横屏 / `9:16` 竖屏）、叙事形态（无对白纯视听 / 纯角色口型对白 / 角色+旁白混合 / 产品演示）。
3. **片库目录与后端**：确认多期片库根目录（如 `films/`），并先静默体检本机 `ffmpeg`、`ffprobe`、`bun`、`gflow` 与 `GEMINI_API_KEY`（缺项直接明说，不擅自换模型）。

对齐后立即执行建档（自动递增期号并创建严格隔离目录与 Schema v1.0 模板）：

```bash
python3.11 -B scripts/init_issue.py /path/to/films \
  --slug <slug> --title "<片名>" --english-title "<ENGLISH TITLE>" \
  --duration "90s (1:30)" --aspect 16:9 --mode semi-auto
```

---

## 二、Agent 执行状态机与主动引导协议（核心循环）

**半自动模式（`semi-auto`）铁律**：每推进完一个阶段，Agent 必须按固定 4 步收尾——
1. 更新本期 `<issue>/project.json`（含对应 `issue.status`）；
2. 运行 `python3.11 -B scripts/validate_issue.py /path/to/films` 确认零结构/越界/媒体报错；
3. 确保 Vite 多期 DI 审片室在线（未启动则执行 `scripts/review.py /path/to/films --open`），给出直达当前工序的 URL；
4. **主动引导用户下一步**：简明汇报本步产出与质检结果、提示审片室核心操作（`↑/↓` 切镜、`←/→` 切工序或步进视频、`G` 光学辅助线、`F` 灯箱、`1–4` 签核 + 「复制本阶段修改单」），并明确给出**下一步的两个选项**（A：复制修改单回贴定向返工；B：确认放行进入下一工序及预计消耗）。

| 阶段 | `issue.status` | Agent 必须完成的生成与质检动作 | 本步完成后必须如何主动引导用户 |
|---|---|---|---|
| **01A · 文字分镜** | `preprod` | 写出故事变化、色板锚点（`palette`）、声音与配乐蓝图、逐镜文字分镜（`shots[]`，暂不含 `keyframe`）；跑 `validate_issue.py`；打开 `#/film/<id>/script` | 「文字分镜已上线审片室。请审阅每镜时长/景别/运镜/动作/光影/拟音（可直接在右侧栏或分镜表改写），**下一步**：有修改请点底部「复制本阶段修改单」粘给我；若文字分镜锁定，请回复 **『确认分镜，开始生成定妆与逐镜关键帧』**。」 |
| **01B + 02 · 视觉定调与逐镜 Keyframe** | `lookdev` | ① 先生成角色三视图/多状态派生与空景锚点图至 `assets/`（`Nano Banana 3`）；② 基于已锁定的 `assets/` 为**每一镜**生成 16:9 高清分镜关键帧至 `keyframes/KF_SHOT_XX.*`（`GPT Image 1536×864` 或 `Nano Banana 3 i2i`）；③ 逐张视觉目检脸/服化/光影无错漏；④ 写入 `assets[]` 与 `shots[].keyframe`，跑 `validate_issue.py`（审片室自动 HMR 热更新） | 「已完成全部定妆母图与逐镜 16:9 Keyframe（审片室已热更新）。请按 `↑/↓` 核对 `01 剧作分镜` 画面与 `02 视觉定调` 人物骨相（按 `F` 进灯箱 `←/→` 翻大图）。**下一步**：标出需重绘项复制修改单贴我（仅重绘问题图）；全部定调满意请回复 **『定调通过，试拍第 1 镜』**。」 |
| **03 · 每日样片** | `dailies` | ① 查 `gflow credits` 记起始余额；② **先试拍 `SHOT_01` 验收**，核算单秒积分与总预算并向用户简报（无异常再按幕串行拍完其余镜头，高难写字/形变用首尾双帧插值，连续空间位移用 `extract_last_frame.py` 尾帧接力，提示词末尾禁 BGM）；③ 写入 `shots[].clip` 与 `trim_start`/`trim_end`/`xfade_after`，跑 `validate_issue.py` | 「全部样片已拍摄完毕并热更新至 `03 每日样片`（附本次实际积分消耗）。请点 **『从第 1 镜连播』** 查全片节奏，用 `↑/↓` 切镜、`←/→` 逐秒/逐帧核查并对照右侧 Keyframe 与定妆母图。**下一步**：若某镜需重拍或改入出点，请复制修改单贴我；全部过检请回复 **『样片过检，开始配乐精剪与院线海报』**。」 |
| **04 · 精剪、混录与院线海报** | `mixing` | ① 用 **Lyria 4** 生成整轨 48kHz 原声配乐（有对白用 **Gemini 3.8 Flash TTS** 并按台词时间窗精准闪避）；② 合版 24fps 精剪成片 + 导出无损分轨 `output/stems/{mix,score,foley,...}.wav`，校验 `-14 LUFS` 响度；③ 用 `package.py qa-sheet` 出 4×4 抽帧联系表；④ **专门绘制院线级 3:4 竖版海报**（`1536×2048` 融合实拍角色/场景/意象 + 电影级书法片名与底部演职栏，存原图 `output/poster_3x4_master.png` 与发行版 `output/cover_3x4.jpg`，高清目检无错笔/乱码）；⑤ 写入 `cut` 与 `poster`，跑 `validate_issue.py` | 「精剪合版、多轨分轨、院线级 3:4 海报与 4×4 抽帧表已上线 `04 精剪混录`。请全片监看并逐条独奏试听配乐/拟音轨、点击海报放大核验排版。**下一步**：如需调剪点/音量/重绘海报请贴修改单；满意请回复 **『锁定精剪，完成母版交付』**。」 |
| **05 · 母版交付与归档** | `mastered` | ① 按需升清 1080p/4K 并运行 `ffmpeg -xerror` 零解码错误校验 + `ffprobe` 帧数/24fps/响度实测；② 补全 `delivery.specs` 与脱敏 `delivery.ledger`（零个人邮箱/账号/密钥），置 `issue.status = "mastered"`；③ 跑全库 `validate_issue.py /path/to/films` 必须全绿通过 | 「本期《片名》已通过全量质检并正式入库多期放映厅（`#/` 大厅与 `05 母版交付` 均可随时回看），附实测规格与积分总账。**下一步**：你可以随时在大厅点海报回看本片，如需局部精修重剪、导出分享版或开拍下一期新故事，直接告诉我。」 |

- **自动模式（`auto`）**：自主串联执行 `01A → 01B+02 → 03（仍须先试拍第 1 镜止损）→ 04 → 05`，每步内部自检并自动重抽不合格单镜；最终跑通全库 `validate_issue.py` 并打开放映厅大厅向用户汇报与引导复看。
- **处理用户修改单原则**：收到用户贴回的 Markdown 修改单后，**严禁重抽或改动已签核项**；仅针对标为修改/重拍的 ID 返工，更新文件后重跑 `validate_issue.py`，再主动汇报修改结果并确认是否推进下一工序。

---

## 三、多期隔离目录与 `project.json` 关键字段

每一期必须独立存放，所有路径严格相对本期目录，绝不为每期单独手写 HTML：

```text
<films-library>/
├── 001-<slug>/
│   ├── project.json       # Schema v1.0 唯一事实源（必填：schema_version/id/title/english_title/issue/logline/aspect/fps/poster/palette/assets/shots/cut/delivery）
│   ├── keyframes/         # 01B 逐镜 16:9 分镜关键帧（KF_SHOT_XX.*）
│   ├── assets/            # 02 视觉定调母图（角色三视图、场景、道具、首尾帧）
│   ├── clips/             # 03 每日样片视频（SHOT_XX.mp4）
│   ├── audio/             # Lyria 4 配乐与 TTS 原始母轨
│   ├── output/            # 成片 master.mp4、院线海报 poster_3x4_master.png & cover_3x4.jpg、qa_contact_sheet.jpg、stems/
│   └── production/        # film.json 编排清单、尾帧提取图与过程脚本
└── 002-<slug>/            # 与第 01 期完全隔离
```

完整 Schema v1.0 字段表、状态枚举与修改单格式见 [多期规范与动态 DI 审片室](references/workflow-modes.md)。

---

## 四、导演、锁脸、声音与生成铁律（按需深入阅读）

1. **生成命令全集（怎么调用模型与脚本）**：见 [全链路生成命令手册](references/generation-commands.md)（含环境体检、`init_issue.py`、Flow `t2i/i2i/i2v/r2v/双帧`、`gemini_media.py`、院线海报与 `ffprobe` 质检命令）。
2. **导演叙事与防漂移**：先找人物变化与因果；角色跨场换装基于首张脸 `i2i` 派生；零脏参考；写实全局锁词禁 `supernatural`/魔幻词；高难写字/形变拆成首尾双帧插值与尾帧接力。详见 [导演与分镜](references/direction.md)。
3. **声音与配乐铁律**：视频提示词末尾强制禁 BGM；Lyria 4 谱写整轨真器乐；中文原生口型物理规避高危多音字（`降/了/长/朝/重/行/燕/单`）；有对白按台词时间窗精准闪避配乐。详见 [表演、配乐与声音剪辑](references/sound.md)。
4. **编排清单与断点复用**：`film.json` 支持 `r2v`、`end_frame`、`chain_from` 与 SHA-256 增量重剪。详见 [film.json 编排格式](references/manifest.md)。
5. **屏幕、院线海报、精剪与归档**：详见 [屏幕、名牌、院线海报与尾卡](references/screens-and-covers.md) 与 [精剪、高清与交付](references/post.md)。
