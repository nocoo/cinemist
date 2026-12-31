# Movie Maker · AI 电影短片双模式导演、动态审片与剪辑 Skill

> 从一句故事创意到 1080p24 套底高清母版、3:4 发行海报封面、4×4 全片质检联系表与无损音频分轨——原生内置 **「自动一步出片」** 与 **「半自动轻量 Vite 动态 DI 审片室」** 双工作流，兼容 Google Flow（`gflow-cli`）与 Gemini API 双后端，开箱即用。

![《绿衣女》90 秒 12 镜无对白东方志怪短片实测成片剧照：暖烛白宣纸「谢」字、翠绿小蜂振翅穿窗飞向冷月古刹](assets/showcase_lvyinv.jpg)

*实测成片剧照：全流程使用本 Skill 制作的 90 秒 12 镜无对白纯视听短片《绿衣女》（取材自《聊斋志异》）——Nano Banana 3 锁死角色/场景与宣纸「谢」字首尾帧 + Omni 1.2 Flash 多参考与双帧插值拍摄 + Lyria 4 极简古琴洞箫真配乐 + 24fps 精剪母带。脱敏分镜与工程模板见 [`examples/lvyinv-90s/`](examples/lvyinv-90s/)。*

---

## 核心特性

### 1. 自动 / 半自动双模式 + 轻量 Vite 动态 DI 审片室

大多数 AI 视频工具要么“盲抽一锅端、抽完发现第 2 镜脸崩了全片返工”，要么全程手点网页效率极低。`movie-maker` 原生提供两种工作流：

- **半自动审片模式（`semi-auto`，精细创作推荐）**：内置基于 **Bun + Vite 6 + TypeScript（MVVM 架构，产物 <25 KB gzip）** 的满屏自适应 **DI 审片控制台（`studio/`）**，动态读取片单目录的 `project.json` 并以 HTTP Range 流式播放音视频，文件一有更新即通过 HMR 自动热刷新，覆盖影视行业五大制片工序：
  1. **01 剧作与分镜（`PRE-PROD // STORYBOARD`）**：全宽展示故事梗概、色彩脚本（Color Script）、声音架构与分镜头脚本，支持「分镜墙 / 表格式分镜单」切换与原地编辑，一键复制本阶段修改单。
  2. **02 视觉定调（`ART // LOOKDEV`）**：满屏三栏 DI 监看台核验角色三视图、场景概念与关键帧锚点，内置 `2.39:1` 宽银幕/三分法光学构图线、全屏灯箱与图墙全览，仅重绘被标需修改的资产。
  3. **03 每日样片（`PROD // DAILIES`）**：比例光学时间轴连续串播（Play Reel）+ SMPTE 时码 + 侧栏对照第 02 阶段定妆母图，直接微调 `IN / OUT / XFADE` 剪点或标记退回重拍。
  4. **04 精剪与混录（`POST // FINE CUT & MIX`）**：24fps 精剪合版监看 + 无损分轨互斥独奏监听（`mix` / `score` / `foley`）+ 3:4 发行海报与 4×4 抽帧检视表复核。
  5. **05 母版交付（`DI // MASTERING`）**：套底母版终审、广播级 EBU R128 响度与帧率质检、制片台账与归档物料签核。
- **自动模式（`auto`）**：当你已有锁定分镜或想快速验证创意时，Agent 自动完成母图目检、首镜试拍核算、分幕拍摄、异常单镜重抽、配乐混音与母版交付。

### 2. 工业级电影制作方法论

- **角色与场景强锁**：角色三视图 + 跨场换装多状态派生（`CHAR_01A` → `CHAR_01B`）+ 空景美术母图 + 零脏参考图铁律，跨光影切镜不换脸、不串场。
- **高难镜头工程解法**：
  - 多参考图生视频（`r2v`，Omni 1.2 Flash 最多 7 张参考图）锁死双人同框与房间布局；
  - 首尾双帧插值（`i2v` + `--initial-frame` + `--end-frame`）攻克昆虫写汉字、精确构图演变等 AI 视频死穴；
  - 尾帧无缝接力（`chain_from`）把跨镜大范围空间位移焊成一镜到底，杜绝空间透视崩坏。
- **声音设计为核心**：视频生成强制禁 BGM、只留真实环境拟音；配乐由 **Lyria 4** 按节拍情绪曲线谱写整轨真器乐；人声由 **Gemini 3.8 Flash TTS** 或原生口型完成（内置中文高危多音字与防吞字排雷清单）；支持 24fps 帧级精确剪辑与 48 kHz 五分轨（`dialogue` / `narration` / `score` / `ambience` / `foley`）无损混音。
- **SHA-256 断点续传与增量重剪**：`film.build/history.json` 哈希校验每条生成请求与参考图内容；只改剪辑入出点、时长、音量、叠层或输出分辨率时 100% 复用已有原片，零重复扣费。

---

## 支持的模型与后端

本仓库不含任何个人账号配置或密钥，所有认证均通过用户本机环境变量或 CLI 会话独立管理。

| 能力 | 推荐模型 | 接入后端 | 关键规格 |
|---|---|---|---|
| 角色三视图 / 场景母图 / 关键帧 | `Nano Banana 3`（`nano3` / `gemini-nano-banana-3`）、`Nano Banana 2.1`（`nano2.1`） | Google Flow（`gflow-cli`）或 Gemini API | 最高 2K 原生出图，支持多参考图 `i2i` 派生（Flow 最多 14 图） |
| 音画同出视频 / 多参考 / 首尾帧 | `Gemini Omni 1.2 Flash`（`omni-1.2-flash`） | Google Flow（`gflow-cli`）或 Gemini API | `3–15s`、16:9 / 9:16、多参考 `r2v` 最多 7 图、双帧插值 ≤10s、支持 `extend` |
| 轻量连续镜头视频 | `Veo 3.1 Lite`（`veo-lite`） | Google Flow（`gflow-cli`） | `4 / 6 / 8s`、最多 3 参考图、支持 `chain` |
| 电影原声配乐 | `Lyria 4`（`lyria-4`） | Gemini API（`GEMINI_API_KEY`） | 48 kHz 立体声无损 WAV / MP3，按段落情绪与器乐提示生成 |
| 多语种角色配音 / 旁白 | `Gemini 3.8 Flash TTS`（`gemini-3.8-flash-tts`） | Gemini API（`GEMINI_API_KEY`） | 支持固定角色声线 + 逐句表演意图提示 |
| 自定义图像后端（可选） | `GPT Image` 或任意自定义脚本 | `--skills` 插件目录 | 兼容外部生成脚本扩展 |

---

## 快速安装与使用

### 环境要求

- Python `3.11+`
- `ffmpeg` 与 `ffprobe`（需包含 `libx264` 与 `aac` 编码器）
- [Bun](https://bun.sh/) `1.5+`（用于运行轻量 Vite 动态 DI 审片控制台 `studio/`）
- 可选：`pip install pillow`（用于渲染 3:4 书法海报封面）
- 按需配置后端：
  - **Google Flow 后端**：安装 [`gflow-cli`](https://pypi.org/project/gflow-cli/)（`uv tool install 'gflow-cli[chain]'`）并完成你自己的账号登录（`gflow auth login --browser chrome`）；
  - **Gemini API 后端**：在终端配置你自己的 `export GEMINI_API_KEY="..."`。

### 作为 Agent Skill 安装

将本仓库克隆到你的 Agent 技能目录（如 `~/.agents/skills/movie-maker`），或直接把仓库地址交给支持 Agent Skills 的工具（Antigravity / Claude Code / Codex）加载即可。

### 常用命令

```bash
# 1. 半自动审片模式：安装并启动轻量 Vite 动态 DI 审片室（支持 HMR 自动热更新）
cd studio && bun install && cd ..
python3.11 -B scripts/review.py /path/to/<project> --open

# 也可离线校验项目清单与五阶段就绪状态
python3.11 -B scripts/review.py examples/lvyinv-90s/project.json --check

# 2. 编排器：离线规划时间线与预算 → 本地合成 → 提交待生成任务
python3.11 -B scripts/movie.py plan /path/to/film.json
python3.11 -B scripts/movie.py run  /path/to/film.json
python3.11 -B scripts/movie.py run  /path/to/film.json --generate

# 3. 包装与质检：一键生成 4×4 全片 QA 联系表、3:4 海报封面与尾帧接力图
python3.11 -B scripts/package.py qa-sheet /path/to/movie.mp4 -o /path/to/qa_sheet.jpg
python3.11 -B scripts/package.py cover /path/to/movie.mp4 --at 35.0 --title "绿衣女" --subtitle "聊斋志异" -o /path/to/cover_3x4.jpg
python3.11 -B scripts/extract_last_frame.py /path/to/shot08.mp4 -o /path/to/tail_shot08.jpg

# 4. 运行自动化测试（Python 编排器 + Bun 审片室）
python3.11 -m unittest discover -s tests -p 'test_*.py'
bun --cwd studio test && bun --cwd studio run check
```

---

## 目录结构

```text
movie-maker/
├── SKILL.md                      # 双模式（自动 / 半自动动态 DI 审片室）Agent Skill 核心规范
├── README.md                     # 中文项目说明与实测剧照展示
├── LICENSE                       # MIT License
├── assets/
│   └── showcase_lvyinv.jpg       # 《绿衣女》1080p24 实测成片剧照
├── studio/                       # 轻量 Vite + TypeScript (MVVM) 全宽动态 DI 审片控制台
│   ├── server/filmPlugin.ts      # 动态加载 project.json、Range 音视频流与 HMR 文件监听
│   ├── src/model/                # 五阶段影视工序定义与审片状态持久化
│   ├── src/viewmodel/            # 审片室状态机与修改单导出逻辑
│   ├── src/view/                 # 剧作分镜 / 视觉定调 / 每日样片 / 精剪混录 / 母版交付视图
│   ├── src/styles/               # WE3-GRID 暗房/工程蓝图双主题与满屏响应式样式
│   └── tests/studio.test.ts      # Bun 单元测试
├── references/
│   ├── workflow-modes.md         # 自动模式与轻量 Vite 动态 DI 审片控制台规范
│   ├── direction.md              # 导演叙事、分镜表、多状态角色锁脸与防漂移铁律
│   ├── sound.md                  # 角色声线卡、Lyria 4 配乐、多音字排雷与五分轨混音
│   ├── manifest.md               # film.json（含 r2v / 双帧 / 尾帧接力）与 project.json 规范
│   ├── screens-and-covers.md     # 产品屏幕替换、透视合成、竖排名牌、碑文与封面
│   └── post.md                   # 精剪、升清、EBU R128 验收与工程归档
├── scripts/
│   ├── movie.py                  # 主编排器（plan / run / --generate / --retry / 积分账本）
│   ├── plan.py                   # 离线清单校验与帧级时间线编译器
│   ├── media.py                  # FFmpeg 24fps 帧级合成、透明叠层与 5 分轨导出引擎
│   ├── gemini_media.py           # 零依赖直连 Gemini API 助手（Nano Banana 3 / TTS / Lyria 4）
│   ├── review.py                 # Vite 动态 DI 审片控制台启动器与清单校验器
│   ├── package.py                # 3:4 封面与 QA 联系表打包工具
│   └── extract_last_frame.py     # 跨镜接力尾帧提取器
├── examples/
│   └── lvyinv-90s/               # 脱敏版《绿衣女》90 秒 12 镜分镜脚本与审片清单示例
└── tests/
    └── test_movie.py             # 编排器、r2v/双帧/接力、审片校验与打包器自动化测试
```

---

## 参考与致谢

本 Skill 在原有个人 `movie-maker` 导演与 24fps 五分轨编排器基础上，深度融合并吸收了社区在 AI 电影级短片制作上的实战方法论，特别致谢：

- **X 实战长文**：[@DDJCXX](https://x.com/DDJCXX/status/2138123396580041179) — *《0旁白、零换脸、零外包！我用Google Flow+Omni拍出电影级《文天祥》，开源成Skill直接抄》*
- **MIT 开源参考项目**：[`history-epic-cinema-studio`](https://github.com/10291124jcjc-dotcom/history-epic-cinema-studio)（在多状态母图锁脸、中文高危多音字排雷、零脏参考、尾帧快照接力与台词窗配乐闪避上的实测总结）

## License

[MIT License](LICENSE)
