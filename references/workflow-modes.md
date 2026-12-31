# 双模式与轻量 Vite 动态 DI 审片控制台

`movie-maker` 支持 **自动模式（`auto`）** 与 **半自动审片模式（`semi-auto`）**。用户未明确指定时，优先确认想走哪种模式；精细剧情片与商业发布片默认推荐 `semi-auto`。

---

## 1. 模式对比与触发规则

| 维度 | 自动模式（`auto`） | 半自动审片模式（`semi-auto`） |
|---|---|---|
| 典型指令 | 「直接拍完」「一步到位」「自动跑通」「先出完整样片」 | 「半自动」「每步让我确认」「打开审片室」「逐镜审片」 |
| 中间确认 | Agent 自主逐镜目检并自动重抽问题镜 | 通过 **轻量 Vite 动态 DI 审片室（`studio/`）** 按影视制片五大工序推进，用户随时回看并一键导出修改单 |
| 成本控制 | 先试第 1 镜核算余额，异常及时止损 | 先定剧作分镜 → 再锁视觉定调 → 再验每日样片 → 精剪混录 → 套底母版，最大限度避免全片返工 |

---

## 2. 启动轻量 Vite 动态 DI 审片室

`studio/` 是基于 Bun + Vite 6 + TypeScript（MVVM 架构，无重型前端框架，构建产物 <25 KB gzip）的满屏自适应审片控制台：

- **动态加载与流式媒体**：内置 Vite 插件读取指定片单目录的 `project.json`（`GET /api/project`），并以完整 HTTP `Range` (`206 Partial Content`) 流式提供本地图像、视频与无损 WAV 音轨（`GET /media/*`），拖动进度条无卡顿。
- **实时热更新（Live Sync）**：监听片单目录的 `project.json` 及 `01_assets/`、`02_clips/`、`04_audio/`、`05_output/` 变动；每当 Agent 更新剧本、补拍定妆图或重抽样片，审片室自动通过 Vite HMR 刷新最新片源，同时保留用户当前审片进度与批注。
- **全宽沉浸布局与双主题**：自适应占满任意屏幕宽度（含宽屏/超宽屏），支持 **暗房模式（DARK）** 与 **工程蓝图（BLUEPRINT）** 一键切换，跨阶段签核记录统一持久化在浏览器 `localStorage`。

```bash
# 1. 首次安装轻量依赖（仅 vite / typescript，约 19 个包）
cd studio && bun install

# 2. 绑定指定短片目录启动审片室并自动打开浏览器
python3.11 -B scripts/review.py /path/to/<project> --open

# 或直接使用 Bun 启动
MOVIE_PROJECT=/path/to/<project> bun --cwd studio run dev

# 3. 离线校验 project.json 结构与五阶段就绪状态
python3.11 -B scripts/review.py /path/to/<project> --check
```

---

## 3. 影视制片五大审片工序

全部五道工序集成在同一个单页应用内（通过顶部制片管道或底部 **返回上一工序 / 推进至下一工序** 无缝切换与回看）：

### 01 · 剧作与分镜（`#script` · `PRE-PROD // STORYBOARD`）

- **审阅内容**：顶部全宽 4 栏制片档案（故事梗概、色彩脚本 Color Script LUT、声音架构、制片引擎规格），下方支持 **「分镜墙（GRID）」** 与 **「表格式分镜单（SHEET）」** 一键切换与状态筛选。
- **导演操作**：原地编辑任意镜头的时长、景别、运镜、画面动作、光影与拟音，标记 `定稿 / 修改脚本 / 删减镜头 / 待议`，点击 **「复制本阶段修改单」** 贴回对话。

### 02 · 视觉定调（`#lookdev` · `ART // LOOKDEV`）

- **审阅内容**：全宽三栏 DI 监看台——左侧美术资产序列、中间校准 16:9 主监看屏（按 `G` 开关 `2.39:1` 宽银幕与三分法光学辅助线，按 `F` 进入全屏灯箱）、右侧资产场记与提示词检视栏；支持一键切换 **「图墙全览」** 横向核验全片色温统一性。
- **导演操作**：标记 `定妆通过 / 局部精修 / 重定构图 / 待定`（快捷键 `1–4`），Agent **仅重绘标为需修改的母图**，保存后网页自动热刷新。

### 03 · 每日样片（`#dailies` · `PROD // DAILIES`）

- **审阅内容**：全宽三栏剧场级审片台——左侧样片序列、中间 16:9 连播监看屏（支持 **「从第 1 镜连播」** 与 SMPTE 时码）、下方全宽比例光学时间轴（按每镜时长等比排布并着色展示签核状态）、右侧镜头场记栏内嵌 **第 02 阶段定妆母图对照缩略图**（点击放大对照）及 `入点 IN / 出点 OUT / 叠化 XFADE` 数值微调。
- **导演操作**：标记 `样片过检 / 微调剪点 / 退回重拍 / 修正拟音`，Agent 仅重拍退回镜头并应用新剪点。

### 04 · 精剪与混录（`#mixing` · `POST // FINE CUT & MIX`）

- **审阅内容**：左侧全宽 24fps 精剪合版监看屏与技术指标，右侧 **多轨混录互斥独奏机架**（`mix.wav` / `score.wav` / `foley.wav`，点击任意分轨自动暂停其余音轨并激活电平动画）以及 3:4 发行海报与 4×4 抽帧检视表。
- **导演操作**：标记 `锁定精剪 / 调整剪辑 / 重混音轨 / 重制物料`。

### 05 · 母版交付（`#mastering` · `DI // MASTERING`）

- **审阅内容**：套底 1080p/4K 母版终审、广播级技术质检指标（分辨率、帧率、响度、零解码错误）、制片与算力台账，以及底部全宽发行海报与 16 帧质检联系表展示。
- **导演操作**：标记 `签核发行 / 退回修订` 并归档。

---

## 4. 处理用户贴回的审片修改单

点击 **「复制本阶段修改单」** 或 **「导出全流程审片单」** 后，会生成如下结构化 Markdown：

```markdown
# 审片修改单 · 《绿衣女》 · 03 每日样片审片室 (PROD // DAILIES)

## 签核通过（13 项）
SHOT_01, SHOT_02, ...

## 需修订与返工（1 项）
- **SHOT_06** [退回重拍 (RETAKE)]
  意见：烛火晃动幅度再收敛一些，保持面部温暖伦勃朗光
  修改 `trim_end`：6.75

## 导演审片总批注
其余镜头节奏满意，重拍完 SHOT_06 后直接推进至精剪与混录。
```

Agent 处理铁律：
1. **已签核项严禁重抽或改动**，保持原文件与检查点不变；
2. 逐条执行「需修订与返工」中的改动并更新 `project.json`（审片室自动通过 HMR 热更新）；
3. 若用户在导演批注中授权直接推进，自检达标后立刻进入下一工序。

---

## 5. `project.json` 结构速查

```json
{
  "id": "my-short-film",
  "title": "短片标题",
  "mode": "semi-auto",
  "logline": "一句话核心变化与故事概述",
  "duration_target": "90s",
  "aspect": "16:9",
  "dialogue_mode": "无对白纯视听 / 纯角色对白 / 混合旁白",
  "continuity": "全局影像质感、光影与镜头语言描述",
  "sound_design": "配乐器乐走向与关键环境拟音设计",
  "models": {
    "image": "Nano Banana 3",
    "video": "Gemini Omni 1.2 Flash",
    "music": "Lyria 4"
  },
  "palette": [
    { "name": "冷青夜色", "hex": "#1A2634" },
    { "name": "暖黄烛光", "hex": "#E8A856" },
    { "name": "翡翠绿焦点", "hex": "#2E8B57" }
  ],
  "assets": [
    { "id": "CHAR_01", "role": "主角三视图", "model": "Nano Banana 3", "aspect": "16:9", "file": "01_assets/CHAR_01.jpg", "refs": [], "prompt": "..." }
  ],
  "shots": [
    {
      "id": "SHOT_01", "scene": "古寺远景", "timecode": "0:00-0:07", "duration": 7,
      "mode": "i2v", "shot_size": "大远景", "camera": "缓慢推进",
      "action": "...", "lighting": "...", "audio": "...",
      "refs": ["SCENE_01"], "clip": "02_clips/SHOT_01.mp4",
      "trim_start": 0.05, "trim_end": 6.95, "xfade_after": 0.35
    }
  ],
  "cut": {
    "video": "05_output/master_1080p24.mp4",
    "cover": "05_output/cover_3x4.jpg",
    "qa_sheet": "05_output/qa_contact_sheet.jpg",
    "specs": { "RESOLUTION": "1920×1080", "FRAME RATE": "24.000 FPS", "LOUDNESS": "-14.0 LUFS" },
    "stems": [
      { "id": "mix", "label": "总混音母带 · mix.wav", "file": "05_output/stems/mix.wav" },
      { "id": "score", "label": "原声配乐轨 · score.wav", "file": "05_output/stems/score.wav" },
      { "id": "foley", "label": "环境拟音轨 · foley.wav", "file": "05_output/stems/foley.wav" }
    ]
  }
}
```
