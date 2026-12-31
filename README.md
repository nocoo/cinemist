<p align="left">
  <img src="logo.png" alt="Cinemist 烟影 Logo" width="76" />
</p>

# Cinemist（烟影）· Movie Maker

> **Cinemist（烟影）= Cine（电影）+ Mist（山岚雾气）** —— 从一句故事创意到 1080p24 套底高清母版、院线级 3:4 竖版海报、4×4 全片质检联系表与无损音频分轨。原生内置 **「自动一步出片」** 与 **「半自动轻量 Vite 多期放映厅 + DI 审片室」** 双工作流，每期仅凭一个独立 `project.json` 与自包含资源目录动态渲染，内置 JSON 与媒体完整性校验脚本，兼容 Google Flow（`gflow-cli`）与 Gemini API 双后端。

![《绿衣女》90 秒 12 镜无对白东方志怪短片实测成片剧照：暖烛白宣纸「谢」字、翠绿小蜂振翅穿窗飞向冷月古刹](assets/showcase_lvyinv.jpg)

*实测成片剧照：全流程使用本 Skill 制作的 90 秒 12 镜无对白纯视听短片《绿衣女》（取材自《聊斋志异》）——Nano Banana 3 锁死角色/场景与宣纸「谢」字首尾帧 + GPT Image 院线级 3:4 海报 + Omni 1.2 Flash 多参考与双帧插值拍摄 + Lyria 4 极简古琴洞箫真配乐 + 24fps 精剪母带。脱敏分镜与 Schema v1.0 模板见 [`examples/lvyinv-90s/`](examples/lvyinv-90s/)。*

---

## 核心特性

### 1. 多期剧目放映厅 + 轻量 Vite 动态 DI 审片室（单 JSON 驱动，零重复 HTML）

告别“每做一期手写一套长得差不多但又不完全一样的 HTML”。`movie-maker` 内置基于 **Bun + Vite 7 + TypeScript（MVVM 架构，产物 ~26 KB gzip）** 的满屏自适应 **DI 放映厅与审片控制台（`studio/`）**，同时支持本地实时热更新审片与 **Cloudflare Workers + D1 + R2 一键手动发布**：

- **外层「剧目放映厅」（Multi-Issue Repertoire Hall）**：自动扫描片库目录下所有独立的 `<issue>/project.json`，以 **3:4 院线级竖版海报** 展映每一期短片，一屏展示期号、制片日期、状态、片长、分辨率、帧率、响度、色彩脚本、使用模型与台账，支持「剧目展映 / 海报墙」切换、状态筛选与检索；**点击海报即可进入当期全流程 DI 审片室**。
- **单期独立隔离 + 实时热更新（HMR）**：每一期资源严格隔离在自己的目录（`assets/`、`clips/`、`audio/`、`output/`），服务端按 `/media/<issueId>/*` 独立流式传输（支持 HTTP `Range` 拖动无卡顿），磁盘更新 `project.json` 或新素材时网页自动热刷新。
- **影视行业六大制片工序**：
  1. **01 剧作与分镜（`PRE-PROD // STORYBOARD`）**：先文字分镜确认、再逐镜生图作为 16:9 Keyframe；满屏三栏「分镜监看台」（可切图文分镜墙/分镜表），原地编辑并一键导出修改单。
  2. **02 视觉定调（`ART // LOOKDEV`）**：满屏三栏 DI 监看台核验角色三视图、场景概念与关键帧，内置 `2.39:1` 宽银幕/三分法光学辅助线、全屏灯箱与图墙全览。
  3. **03 角色音色（`AUDIO // VOICE CASTING`）**：为每位角色与旁白选配声线、试听 WAV 样条、核查多音字排雷并锁定跨镜 `voice_lock`（无对白纯视听期数自动标「免配」并跳过）。
  4. **04 每日样片（`PROD // DAILIES`）**：比例光学时间轴连续串播 + SMPTE 时码 + Keyframe 与定妆母图对照，支持 `↑/↓` 切镜、`←/→` 逐秒/逐帧步进与剪点微调。
  5. **05 精剪与混录（`POST // FINE CUT & MIX`）**：24fps 精剪合版监看 + 无损分轨互斥独奏监听（`mix / dialogue / score / foley`）+ 院线海报与 4×4 抽帧检视。
  6. **06 母版交付（`DI // MASTERING`）**：套底母版终审、广播级 EBU R128 响度与帧率质检、制片台账与发行归档签核。
- **严格校验脚本（`scripts/validate_issue.py`）**：一键校验单期或整个多期片库的 `project.json` Schema v1.0、资产交叉引用、目录隔离防越界、`ffprobe` 音视频/3:4 海报解码完整性与隐私防泄漏。
- **Cloudflare R2 + D1 + Workers 手动发布（`scripts/publish_cf.py`）**：经锁定版 `cf` CLI 自动按 `project.json` 分类——重媒体与多规格响应式 WebP 缩略图增量传 R2（SHA-256 去重 + CDN `?v=` 版本戳）、多期目录与分镜元数据同步写入 D1（支持 `--only-mastered` 仅发布已成片期数、自动跳过制作中期数）、纯 SPA + 只读 `/api/*` 部署至 Workers Static Assets，`production/` 与无损母版等中间产物自动留在本地不上传。

### 2. 工业级电影制作方法论

- **角色、场景与核心道具强锁**：角色三视图 + 跨场换装多状态派生 + 空景美术母图 + **核心道具物理规格锁（`hero_props[]` 固定视觉中心道具的尺寸/样式/摆位）** + 零脏参考图铁律，跨景别切镜不换脸、不串场、不变形。
- **切镜独立 Keyframe 与精准控场**：每次镜头切换各自独立设计专属 16:9 Keyframe（不拿前镜尾帧硬衔接新机位导致错位）；多参考 `r2v` 锁死双人同框与房间布局；同一锁定机位内的精细形变/写字再用首尾双帧插值（`--initial-frame` + `--end-frame`）。
- **声音设计为核心**：视频生成强制禁 BGM、只留真实环境拟音；**Lyria 4** 按情绪曲线谱写整轨真器乐；**Gemini 3.8 Flash TTS** 或原生口型配音（内置中文高危多音字排雷）；24fps 帧级剪辑与 48 kHz 五分轨无损混音。
- **院线级 3:4 海报**：按真实院线关键帧海报标准专门绘制（保留原图 PNG 并导出 `1200×1600` 发行版 JPEG），拒绝单帧粗暴叠字。

---

## 支持的模型与后端

本仓库不含任何个人账号配置或密钥，所有认证均通过用户本机环境变量或 CLI 会话独立管理。

| 能力 | 推荐模型 | 接入后端 | 关键规格 |
|---|---|---|---|
| 角色三视图 / 场景母图 / 关键帧 | `Nano Banana 3`（`nano3` / `gemini-nano-banana-3`）、`Nano Banana 2.1` | Google Flow（`gflow-cli`）或 Gemini API | 最高 2K 原生出图，支持多参考图 `i2i` 派生 |
| 院线级 3:4 竖版海报 | `GPT Image` 或 `Nano Banana 3` | 本地图像插件或 Gemini API | `1536×2048` 3:4 竖版关键帧艺术海报 + 发行版 JPEG |
| 音画同出视频 / 多参考 / 首尾帧 | `Gemini Omni 1.2 Flash`（`omni-1.2-flash`） | Google Flow（`gflow-cli`）或 Gemini API | `3–15s`、多参考 `r2v` 最多 7 图、双帧插值 ≤10s、支持 `extend` |
| 轻量连续镜头视频 | `Veo 3.1 Lite`（`veo-lite`） | Google Flow（`gflow-cli`） | `4 / 6 / 8s`、最多 3 参考图、支持 `chain` |
| 电影原声配乐 | `Lyria 4`（`lyria-4`） | Gemini API（`GEMINI_API_KEY`） | 48 kHz 立体声无损 WAV / MP3 |
| 多语种角色配音 / 旁白 | `Gemini 3.8 Flash TTS`（`gemini-3.8-flash-tts`） | Gemini API（`GEMINI_API_KEY`） | 固定角色声线 + 逐句表演意图提示 |

---

## 快速安装与使用

### 环境要求

- Python `3.11+`、`ffmpeg` 与 `ffprobe`
- [Bun](https://bun.sh/) `1.5+`（用于运行轻量 Vite 多期放映厅与 DI 审片室 `studio/`）
- 按需配置 `gflow-cli` 或 `GEMINI_API_KEY`

### 常用命令

```bash
# 1. 新建独立一期（自动编号 + Schema v1.0 模板 + 隔离目录）并校验整个片库
python3.11 -B scripts/init_issue.py /path/to/films --slug snow-bridge --title "雪桥"
python3.11 -B scripts/validate_issue.py /path/to/films
python3.11 -B scripts/validate_issue.py examples/lvyinv-90s --skip-media

# 2. 安装并启动轻量 Vite 多期剧目放映厅 + DI 审片室（自动打开 Chrome）
cd studio && bun install && cd ..
python3.11 -B scripts/review.py /path/to/films --open

# 3. 编排器：离线规划时间线与预算 → 本地合成 → 提交待生成任务
python3.11 -B scripts/movie.py plan /path/to/film.json
python3.11 -B scripts/movie.py run  /path/to/film.json --generate

# 4. 手动发布到 Cloudflare R2 + D1 + Workers（先 dry-run 预演，确认后去掉 --dry-run 发布）
python3.11 -B scripts/publish_cf.py /path/to/films --dry-run \
  --bucket <r2-bucket> --cdn-base https://<cdn-domain> --d1-id <d1-uuid> --domain <studio-domain>

# 5. 运行自动化测试（Python 编排器/校验器/发布分类器 + Bun 放映厅/审片室 + cf 类型检查）
python3.11 -m unittest discover -s tests -p 'test_*.py'
bun --cwd studio test && bun --cwd studio run check
```

---

## 目录结构

```text
movie-maker/
├── logo.png                      # Cinemist（烟影）品牌主视觉 Logo（1024×1024 透明底 PNG）
├── SKILL.md                      # 双模式、多期隔离契约与动态 DI 审片室核心规范
├── README.md                     # 中文项目说明与实测剧照展示
├── LICENSE                       # MIT License
├── assets/
│   └── showcase_lvyinv.jpg       # 《绿衣女》1080p24 实测成片剧照
├── studio/                       # 轻量 Vite 7 + TypeScript (MVVM) 多期放映厅与 DI 审片室
│   ├── cloudflare.config.ts      # cf CLI Worker 配置（Static Assets / D1 / Observability）
│   ├── migrations/0001_init.sql  # Cloudflare D1 多期剧目数据库表结构与索引
│   ├── worker/index.ts           # Cloudflare Worker 入口（D1 驱动 /api/* + ASSETS）
│   ├── server/filmPlugin.ts      # 本地开发多期扫描、分期隔离 Range 媒体流与 HMR 热监听
│   ├── src/model/                # 六大影视工序定义、Schema 类型与签核持久化
│   ├── src/viewmodel/            # 放映厅大厅 + 审片室状态机与修改单导出
│   ├── src/view/                 # 剧目放映厅（Lobby）+ 六大工序审片视图
│   ├── src/styles/               # WE3-GRID 暗房/工程蓝图双主题与满屏响应式样式
│   └── tests/studio.test.ts      # Bun 单元测试
├── references/
│   ├── generation-commands.md    # 全链路生成命令手册（Flow / Gemini API / 院线海报 / 质检）
│   ├── cloudflare-publish.md     # Cloudflare R2 + D1 + Workers 手动发布与自动分类规范
│   ├── workflow-modes.md         # 多期目录隔离规范、project.json Schema v1.0 与审片协议
│   ├── direction.md              # 导演叙事、分镜表、多状态角色锁脸与防漂移铁律
│   ├── sound.md                  # 角色声线卡、Lyria 4 配乐、多音字排雷与五分轨混音
│   ├── manifest.md               # film.json 编排格式规范
│   ├── screens-and-covers.md     # 屏幕替换、字幕图层、院线海报与尾卡规范
│   └── post.md                   # 精剪、升清、EBU R128 验收与工程归档
├── scripts/
│   ├── init_issue.py             # 新建独立期数脚手架（自动期号、隔离目录与 Schema v1.0 模板）
│   ├── validate_issue.py         # 单期/多期 JSON 结构、目录隔离、ffprobe 媒体与隐私校验脚本
│   ├── review.py                 # Vite 多期剧目放映厅与 DI 审片室启动器
│   ├── publish_cf.py             # Cloudflare R2/D1/Worker 自动分类、增量同步与 cf CLI 发布脚本
│   ├── movie.py                  # 主编排器（plan / run / --generate / --retry / 积分账本）
│   ├── plan.py                   # 离线清单校验与帧级时间线编译器
│   ├── media.py                  # FFmpeg 24fps 帧级合成、透明叠层与 5 分轨导出引擎
│   ├── gemini_media.py           # 零依赖直连 Gemini API 助手（Nano Banana 3 / TTS / Lyria 4）
│   ├── package.py                # 4×4 QA 联系表与封面打包工具
│   └── extract_last_frame.py     # 跨镜接力尾帧提取器
├── examples/
│   └── lvyinv-90s/               # 脱敏版《绿衣女》Schema v1.0 分镜与 project.json 示例
└── tests/
    └── test_movie.py             # 编排器、多期校验器与审片室自动化测试
```

---

## 参考与致谢

- **X 实战长文**：[@DDJCXX](https://x.com/DDJCXX/status/2138123396580041179) — *《0旁白、零换脸、零外包！我用Google Flow+Omni拍出电影级《文天祥》，开源成Skill直接抄》*
- **MIT 开源参考项目**：[`history-epic-cinema-studio`](https://github.com/10291124jcjc-dotcom/history-epic-cinema-studio)

## License

[MIT License](LICENSE)
