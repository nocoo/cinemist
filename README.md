<p align="center"><img src="logo.png" width="128" alt="Cinemist logo" /></p>
<h1 align="center">Cinemist（烟影）</h1>

<p align="center">Cine（电影）+ Mist（山岚雾气）—— 双模式 AI 电影短片导演工作流、多期剧目放映厅与 DI 审片室。</p>

<p align="center">
  <a href="https://cinemist.hexly.ai">站点</a> ·
  <a href="https://hexly.ai/projects/cinemist">Hexly 目录</a> ·
  <a href="docs/README.en.md">English</a>
</p>

## 这是什么

Cinemist（烟影）是一套面向 AI 电影短片创作的端到端制片工具集与动态 DI 审片控制台。它把「故事立项 → 逐镜分镜与关键帧 → 视觉定调 → 角色音色试听 → 每日样片拍摄 → 24fps 精剪混录 → 母版交付与院线级 3:4 海报」沉淀为可复现的 JSON 驱动流程，同时支持 **自动一步出片** 与 **半自动六工序审片** 两种模式。

每期短片完全隔离在独立的目录中，仅凭一份 `project.json` 与本地素材即可由轻量的 Vite 7 + TypeScript（MVVM）审片室动态渲染，无需为每期手写静态 HTML；成片还可通过锁定版 `cf` CLI 一键分类发布到 Cloudflare Workers + D1 + R2。本仓库不包含任何个人账号、密钥或私有媒体原片，所有生成模型认证均由用户本机环境变量或 CLI 会话独立管理。

<table>
  <tr>
    <td width="33%" align="center" valign="top">
      <img src="https://github.com/user-attachments/assets/00ec13f3-f1f2-4529-bae3-508b47bf0d4f" alt="剧目放映厅暗房模式：展示多期院线海报、技术规格、色彩脚本与制片台账" width="100%" /><br />
      <strong>01 · 剧目放映厅（暗房模式）</strong><br />
      <sub>多期院线海报、技术规格、色彩脚本与算力台账一屏总览</sub>
    </td>
    <td width="33%" align="center" valign="top">
      <img src="https://github.com/user-attachments/assets/52b651a7-ca15-4a4d-83a8-e706464406d6" alt="多期海报墙暗房视图：并排浏览全库 3:4 院线海报并一键进入审片室" width="100%" /><br />
      <strong>02 · 多期海报墙</strong><br />
      <sub>切换海报墙网格浏览全库剧目，点击任意海报直达审片室</sub>
    </td>
    <td width="33%" align="center" valign="top">
      <img src="https://github.com/user-attachments/assets/57bab1a2-d5f1-4f04-8e16-714a7d56ba83" alt="01 剧作分镜三栏监看台：左侧分镜序列、中间 16:9 关键帧与右侧原地脚本编辑" width="100%" /><br />
      <strong>03 · 01 剧作与分镜关键帧</strong><br />
      <sub>三栏监看台逐镜对照 16:9 关键帧，原地改写脚本与镜头参数</sub>
    </td>
  </tr>
  <tr>
    <td width="33%" align="center" valign="top">
      <img src="https://github.com/user-attachments/assets/abff5ac5-5bd0-4e29-b5f4-bbf82bf38226" alt="02 视觉定调监看台：2.5K 古寺空景母图叠加 2.39:1 宽银幕与三分法光学辅助线" width="100%" /><br />
      <strong>04 · 02 视觉定调与光学辅助线</strong><br />
      <sub>2.5K 视网膜级定妆母图，内置 2.39:1 宽银幕与三分法辅助线</sub>
    </td>
    <td width="33%" align="center" valign="top">
      <img src="https://github.com/user-attachments/assets/45e3e965-2ded-415f-95a2-92f974ab6948" alt="03 角色音色试听台：角色三视图、声线参数、多音字排雷标与 WAV 试听播放器" width="100%" /><br />
      <strong>05 · 03 角色音色试听台</strong><br />
      <sub>角色声线卡、多音字排雷核验与 Gemini TTS 样条在线试听</sub>
    </td>
    <td width="33%" align="center" valign="top">
      <img src="https://github.com/user-attachments/assets/c095c8e9-ee55-4fde-bc05-0492ccf17a77" alt="04 每日样片审片室：比例光学时间轴连续串播并对照关键帧与定妆母图" width="100%" /><br />
      <strong>06 · 04 每日样片与光学时间轴</strong><br />
      <sub>比例光学时间轴串播、SMPTE 时码与关键帧/定妆参考对照</sub>
    </td>
  </tr>
  <tr>
    <td width="33%" align="center" valign="top">
      <img src="https://github.com/user-attachments/assets/f772a264-a1fa-4e15-9570-8bba2153fe94" alt="05 精剪混录台：24fps 竖排诗句字幕合版、48 kHz 四分轨互斥独奏与 4×4 抽帧表" width="100%" /><br />
      <strong>07 · 05 精剪混录与四分轨独奏</strong><br />
      <sub>24fps 竖排诗句字幕合版、48 kHz 四分轨独奏与 4×4 抽帧检视</sub>
    </td>
    <td width="33%" align="center" valign="top">
      <img src="https://github.com/user-attachments/assets/0669bd5c-31e7-44a1-944f-a9ff27b087b8" alt="06 母版终审：高清套底成片终审、广播级 EBU R128 响度质检与算力制片台账" width="100%" /><br />
      <strong>08 · 06 母版终审与广播级质检</strong><br />
      <sub>高清套底母版终审、EBU R128 响度帧率质检与制片算力台账</sub>
    </td>
    <td width="33%" align="center" valign="top">
      <img src="https://github.com/user-attachments/assets/69131924-9c63-4063-bed3-1fb55fadeb9e" alt="06 母版发行物料：1200×1600 视网膜级 3:4 院线海报与 4×4 全片 16 帧质检联系表" width="100%" /><br />
      <strong>09 · 06 院线海报与全片联系表</strong><br />
      <sub>1200×1600 视网膜级 3:4 发行海报与 16 帧全片连贯性质检表</sub>
    </td>
  </tr>
</table>

打开放映厅即可浏览已成片剧目海报与技术规格，点击任意海报进入该期六道工序 DI 审片室逐镜审看并导出 Markdown 修改单。

## 功能

- **多期剧目放映厅（Repertoire Hall）**：自动扫描片库目录下独立的 `<issue>/project.json`，以 3:4 院线级竖版海报展映各期短片，一屏汇总期号、日期、状态、片长、画幅帧率、色彩脚本、使用模型与制片台账，支持剧目展映 / 海报墙切换、状态筛选与检索。
- **六大影视制片工序审片室（`studio/`）**：
  - **01 剧作与分镜（`PRE-PROD // STORYBOARD`）**：先锁定文字分镜与核心道具物理规格（`hero_props[]`），确认后逐镜生成 16:9 Keyframe，支持分镜监看台 / 图文分镜墙 / 分镜表原地编辑与修改单导出。
  - **02 视觉定调（`ART // LOOKDEV`）**：三栏 DI 监看台检视角色三视图与场景空景母图，内置 `2.39:1` 宽银幕与三分法光学辅助线、全屏灯箱及图墙全览。
  - **03 角色音色（`AUDIO // VOICE CASTING`）**：选配角色声线与跨镜 `voice_lock`，试听 WAV 样条并完成中文多音字排雷；无对白纯视听期数自动标记「免配」。
  - **04 每日样片（`PROD // DAILIES`）**：比例光学时间轴连续串播、SMPTE 时码显示、Keyframe 与定妆母图对照，支持 `↑/↓` 切镜、`←/→` 逐秒/逐帧步进与剪点微调。
  - **05 精剪与混录（`POST // FINE CUT & MIX`）**：24fps 精剪合版监看、48 kHz 无损分轨互斥独奏（`mix / dialogue / score / foley`）与 4×4 抽帧质检表核验。
  - **06 母版交付（`DI // MASTERING`）**：套底母版终审、3:4 院线级发行海报审版、EBU R128 响度与帧率规格核验、制片积分台账与归档签核。
- **多模型编排与预算核算（`scripts/movie.py`）**：离线编译帧级时间线与任务图，支持多参考 `r2v`、首尾双帧插值、断点续跑与 Flow 积分账本；兼容 Google Flow（`gflow-cli`）与 Gemini API（Nano Banana 3 / Omni 1.2 Flash / Veo 3.1 Lite / Lyria 4 / Gemini 3.8 Flash TTS）及 GPT Image 院线海报。
- **强隔离校验与脚手架（`init_issue.py` / `validate_issue.py`）**：一键建档顺延期号与隔离目录，自动校验 `project.json` Schema v1.0、资产交叉引用、目录防越界、`ffprobe` 音视频/海报可读性与隐私防泄漏。
- **Cloudflare R2 + D1 + Workers 分类发布（`publish_cf.py`）**：自动按 `project.json` 分拣四类资产——重媒体与适配视网膜屏的多规格 WebP 派生图（`w480` / `w1200` / `w2560`）SHA-256 增量传 R2；多期目录与详情参数化 upsert 进 D1；前端 SPA 与只读 `/api/*`（写入一律 `405`）部署到 Workers；支持 `--only-mastered` 自动跳过制作中期数，本地过程脚本与无损原轨自动排除。

## 使用

可直接访问公开线上展映站点：[cinemist.hexly.ai](https://cinemist.hexly.ai)（公开只读展映，访问者可在浏览器本地试用审片与复制 Markdown 修改单，不会写入远端数据库）。

在本地创建并审阅自己的短片片库：

```bash
# 1. 新建独立一期（自动编号 + Schema v1.0 模板 + 隔离目录）
python3.11 -B scripts/init_issue.py /path/to/films --slug snow-bridge --title "雪桥"

# 2. 校验单期或整个多期片库（包含示例脱敏模板）
python3.11 -B scripts/validate_issue.py examples/lvyinv-90s --skip-media
python3.11 -B scripts/validate_issue.py /path/to/films

# 3. 启动本地多期剧目放映厅与 DI 审片室（热更新 + HTTP Range 视频流）
python3.11 -B scripts/review.py /path/to/films --open

# 4. 离线规划编排清单并提交生成任务
python3.11 -B scripts/movie.py plan /path/to/film.json
python3.11 -B scripts/movie.py run /path/to/film.json --generate
```

如需手动发布自建片库至 Cloudflare（默认先跑 `--dry-run` 预演，确认后再正式写入）：

```bash
python3.11 -B scripts/publish_cf.py /path/to/films --dry-run \
  --bucket <r2-bucket> --cdn-base https://<cdn-domain> \
  --d1-id <d1-uuid> --domain <studio-domain> --only-mastered
```

## 开发

运行与开发环境要求：

- Python `3.11+`、`ffmpeg`、`ffprobe`（生成 WebP 缩略图建议安装 `cwebp`）
- [Bun](https://bun.sh/) `1.5+`（`studio/package.json` 锁定版本为 `bun@1.5.0`）
- 按需配置本机 `gflow-cli` 会话、`GEMINI_API_KEY` 与 Cloudflare `cf` CLI 认证

初始化并启动本地审片室：

```bash
git clone https://github.com/nocoo/cinemist.git
cd cinemist
cd studio && bun install --frozen-lockfile && cd ..

# 指向本地片库目录启动 Vite 7 审片室（暗房 / 工程蓝图双主题，支持 HMR）
MOVIE_LIBRARY=/path/to/films bun --cwd studio run dev
```

常用 `studio/` 构建与 Cloudflare 命令：

```bash
bun --cwd studio run check         # 格式检查 + Lint（零警告）+ 前端与 Worker 双套类型检查
bun --cwd studio run build         # 构建前端静态资源
bun --cwd studio run cf:types      # 生成 Cloudflare Workers 环境类型声明
bun --cwd studio run cf:build      # 构建 Build Output v1 生产产物
bun --cwd studio run cf:deploy:dry # 预演 Worker 部署（零远端写入）
```

主要目录结构：

| 目录 | 说明 |
| --- | --- |
| `studio/` | Vite 7 + TypeScript（MVVM）多期放映厅、DI 审片室与 Cloudflare Worker / D1 迁移 |
| `scripts/` | 编排器（`movie.py`）、校验器（`validate_issue.py`）、建档、审片启动与 Cloudflare 发布脚本 |
| `references/` | 导演、声音、海报、精剪、生成命令、双模式 Schema 与 Cloudflare 发布规范 |
| `examples/` | 脱敏版《绿衣女》Schema v1.0 分镜与 `project.json` 参考模板 |
| `tests/` | Python 编排器、多期校验器与 Cloudflare 分类发布单测 |

## 测试

自动化测试全部离线或使用临时目录隔离运行，不接触真实 Cloudflare 资源或外部计费接口：

| 层次 | 命令 | 覆盖范围 |
| --- | --- | --- |
| Python 单测 | `python3.11 -B -m unittest discover -s tests -p 'test_*.py' -v` | 编排时间线、r2v/双帧约束、本地合成与 5 分轨、多期隔离校验、Cloudflare 四类分拣与 `only_mastered` 过滤 |
| Studio 单测 | `bun --cwd studio test` | 多期目录发现、跨期越界拦截、路由解析、专业制片术语与 Markdown 修改单导出 |
| Studio 静态检查 | `bun --cwd studio run check` | `bun fmt --check`、`bun lint --max-warnings=0`、前端与 Worker 双套 TypeScript 类型检查 |

## 技术栈

| 部分 | 技术与职责 |
| --- | --- |
| 前端审片室 | Vite 7、TypeScript（MVVM）、原生 CSS（WE3-GRID 暗房 / 工程蓝图双主题与满屏响应式） |
| 边缘服务与存储 | Cloudflare Workers（Static Assets + 只读 `/api/*`）、D1（SQLite 多期索引）、R2（重媒体与 WebP 缩略图 CDN） |
| 工具链与部署 | Bun 1.5+、锁定版 Cloudflare `cf` CLI（`1.4.0`）、`@cloudflare/vite-plugin` |
| 制片与音视频管线 | Python 3.11+、`ffmpeg` / `ffprobe`、`cwebp`、Google Flow（`gflow-cli`）、Gemini API |

## 文档

- [双模式导演工作流与六工序协议（SKILL.md）](SKILL.md)
- [多期目录隔离与 Schema v1.0 规范](references/workflow-modes.md)
- [全链路生成命令手册](references/generation-commands.md)
- [Cloudflare R2 + D1 + Workers 手动发布指南](references/cloudflare-publish.md)
- [导演叙事、分镜与角色锁脸铁律](references/direction.md)
- [角色声线、Lyria 4 配乐与五分轨混音](references/sound.md)
- [屏幕替换、院线海报与尾卡规范](references/screens-and-covers.md)
- [精剪、升清与母版交付验收](references/post.md)
- [编排清单格式规范（film.json）](references/manifest.md)
- [脱敏分镜示例（《绿衣女》90 秒）](examples/lvyinv-90s/project.json)
- [故障复盘（Retrospective.md）](Retrospective.md)

参考与致谢：[@DDJCXX 的 Google Flow + Omni 短片实战分享](https://x.com/DDJCXX/status/2138123396580041179) 与 MIT 开源项目 [`history-epic-cinema-studio`](https://github.com/10291124jcjc-dotcom/history-epic-cinema-studio)。

## 许可证

本项目基于 [MIT License](LICENSE) 开源。
