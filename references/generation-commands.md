# 全链路生成命令手册（Agent 执行速查）

本手册列出从立项建档到母版交付每一步的**确切可执行命令**，供 Agent 在新会话中零歧义落地，不靠猜测参数。

---

## 0. 开工前环境体检

开工前先一次性确认本机可用后端（缺失哪项立即如实告知用户，不私自降级）：

```bash
# 基础音视频与前端工具
command -v python3.11 ffmpeg ffprobe bun

# Google Flow 后端（按需）
gflow auth status --json && gflow credits --json

# Gemini API 后端（按需，确认环境变量非空即可，严禁打印密钥值）
python3.11 -B scripts/gemini_media.py image "check" -o /tmp/check.png --check
```

若使用 `studio/` 动态审片室且首次运行，先安装轻量依赖：

```bash
cd studio && bun install && cd ..
```

---

## 1. 立项建档与启动多期放映厅（Stage 00 → 01A）

```bash
# 自动分配下一期编号并生成完全隔离的目录与 Schema v1.0 project.json
python3.11 -B scripts/init_issue.py /path/to/films \
  --slug my-story \
  --title "故事片名" \
  --english-title "MY STORY" \
  --duration "60s (1:00)" \
  --aspect 16:9 \
  --mode semi-auto \
  --dialogue-mode "无对白 · 纯视听叙事" \
  --tag "东方美学" --tag "24FPS"

# 写入完整 shots[] 文字分镜、palette[] 色板与 sound_design 后校验
python3.11 -B scripts/validate_issue.py /path/to/films

# 启动多期剧目放映厅并在 Chrome 打开（后台持续运行，后续改文件自动 HMR 热更新）
python3.11 -B scripts/review.py /path/to/films --open
```

---

## 2. 视觉定调母图生成（Stage 02：`assets/`）

原则：**先锁定主角三视图、换装多状态派生图、空景锚点图与高难首尾帧，再画逐镜 Keyframe 与拍视频。**

### 后端 A：Google Flow（`gflow-cli`，Nano Banana 3，0 Flow 积分消耗）

```bash
# 创建本期 Flow 项目（记录返回的 project_id）
gflow project create "Issue02_MyStory" --json

# 1. 文生基础定妆三视图 / 空景母图（nano3，16:9）
gflow image t2i --project <PROJECT_ID> --model nano3 --aspect 16:9 --count 1 \
  --out-file /path/to/films/002-my-story/assets/CHAR_01.jpg --json -- \
  "<英文角色三视图提示词，末尾写 STRICTLY ZERO text, ZERO borders, ZERO watermarks>"

# 2. 基于已有定妆图做换装/状态派生或高难关键帧（i2i，最多 14 张参考图）
gflow image i2i --project <PROJECT_ID> --model nano3 --aspect 16:9 --count 1 \
  --ref /path/to/films/002-my-story/assets/CHAR_01.jpg \
  --ref /path/to/films/002-my-story/assets/SCENE_01.jpg \
  --out-file /path/to/films/002-my-story/assets/KEY_12A.jpg --json -- \
  "EXACT SAME character face and room architecture as references..."
```

### 后端 B：Gemini API（内建 `scripts/gemini_media.py`）

```bash
python3.11 -B scripts/gemini_media.py image \
  "<英文提示词>" \
  --model gemini-nano-banana-3 --aspect 16:9 \
  --image /path/to/ref1.jpg \
  -o /path/to/films/002-my-story/assets/CHAR_01.jpg
```

---

## 3. 逐镜分镜关键帧生图（Stage 01B：`keyframes/KF_SHOT_XX.*`）

文字分镜经用户确认后，基于已锁定的 `assets/` 定妆与场景母图，为**每一镜**生成 16:9 高清分镜关键帧（`1536×864` 或原生 2K 16:9）：

- **每次切镜必须独立生成专属 Keyframe，严禁拿前镜尾帧硬接新机位**：不同景别/机位的镜头各自从自己的 16:9 Keyframe 构图出发；
- **视觉中心核心道具尺寸规格强锁**：凡含多镜共用的核心道具（如书桌、兵器、工作台），提示词必须原样粘贴 `project.json` 中 `hero_props[].style_spec` 的尺寸、材质、造型与摆位描述，确保不同景别下大小与款式一致；
- **优先使用本机配置的图像技能（如 `GPT Image` `1536x864 -q high` 传入本镜在场角色与场景参考图）**，或使用 `Nano Banana 3` `i2i`；
- 已作为精确首帧的 2K 锚点图可直接复用到对应 `keyframes/KF_SHOT_XX.jpg`；
- 全部 14 镜写入 `shots[].keyframe`（相对路径如 `"keyframes/KF_SHOT_02.png"`），逐张目检确认脸/服化/光影一致，将 `issue.status` 更新为 `"lookdev"`，跑 `validate_issue.py`（浏览器自动热更新）。

---

## 3B. 角色音色设计与试音样条（Stage 03：`voices/`）

凡启用配音、旁白或原生口型对白的期数，在进入拍片前先为每位角色生成 5–10 秒试音样条供导演在 `03 角色音色` 审片台听审锁定：

```bash
# 使用 Gemini 3.8 Flash TTS 为角色/旁白生成试音样条 WAV
python3.11 -B scripts/gemini_media.py speech \
  "深山古刹，夜雨微寒，唯有一盏孤灯未灭。" \
  --model gemini-3.8-flash-tts \
  --voice Sulafat \
  --style "Warm restrained Chinese literary narrator, close mic, calm measured pace." \
  -o /path/to/films/002-my-story/voices/VOICE_NARRATOR_audition.wav
```

全部试音样条写入 `cast[]`（含 `voice`、`style`、`voice_lock`、`avatar_asset`、`sample_text`、`sample_audio`、`polyphone_checked: true`），将 `issue.status` 置为 `"casting"` 后跑 `validate_issue.py`，在 `03 角色音色` 试听签核后再进每日样片拍摄。

---

## 4. 每日样片拍摄（Stage 04：`clips/SHOT_XX.mp4`）

**强制铁律**：
1. 严格串行执行，开工前后查 `gflow credits --json` 核算真实扣费；
2. **先试拍 `SHOT_01` 验收**，确认画质、无幻觉、扣费正常后再按幕串行拍其余镜头；
3. **切镜必须使用各自独立的 Keyframe 出发，不尝试拿上一镜尾帧去硬衔接新机位**（实测跨机位尾帧续接多半对不上；仅在同一锁定机位内做精细形变时才用首尾双帧）；
4. 提示词中保留核心道具的尺寸、规格与样式锁词（`hero_props[].style_spec`），末尾必写 `STRICTLY NO background music, NO musical instruments, NO singing`；
5. 若账号已迁至 Flow 新版 composer，环境变量加 `GFLOW_CLI_AGENT_CENTRIC_COMPOSER=1`（或在 `film.json` 设 `flow.agent_composer: true`）。

```bash
# 模式 A：单首帧图生视频（i2v，适合定场空镜、微距、单主镜头）
GFLOW_CLI_AGENT_CENTRIC_COMPOSER=1 gflow video i2v \
  --project <PROJECT_ID> --model omni-1.2-flash --aspect 16:9 --resolution 720p --duration 7 \
  --initial-frame /path/to/issue/keyframes/KF_SHOT_01.jpg \
  --out-file /path/to/issue/clips/SHOT_01.mp4 --json -- \
  "ONE continuous uncut FULL-SCREEN shot. <动作与运镜>. STRICTLY NO background music."

# 模式 B：多参考图生视频（r2v，最多 7 张图，适合双人同框、固定书房/人物表演）
GFLOW_CLI_AGENT_CENTRIC_COMPOSER=1 gflow video r2v \
  --project <PROJECT_ID> --model omni-1.2-flash --aspect 16:9 --resolution 720p --duration 8 \
  --ref /path/to/issue/assets/CHAR_01.jpg \
  --ref /path/to/issue/assets/CHAR_02.jpg \
  --ref /path/to/issue/assets/SCENE_02.jpg \
  --out-file /path/to/issue/clips/SHOT_05.mp4 --json -- \
  "ONE continuous uncut FULL-SCREEN shot. <动作与表演>. STRICTLY NO background music."

# 模式 C：同一锁定机位内的首尾双帧插值（≤10s，仅用于不切机位的精细形变/落笔，切镜禁用尾帧硬接）
GFLOW_CLI_AGENT_CENTRIC_COMPOSER=1 gflow video i2v \
  --project <PROJECT_ID> --model omni-1.2-flash --aspect 16:9 --resolution 720p --duration 6 \
  --initial-frame /path/to/issue/assets/KEY_12B_START.jpg \
  --end-frame /path/to/issue/assets/KEY_12B_END.jpg \
  --out-file /path/to/issue/clips/SHOT_12B.mp4 --json -- \
  "ONE continuous uncut FULL-SCREEN locked camera shot. <精准过渡>. STRICTLY NO background music."
```

也可在 `production/film.json` 中声明完整镜头清单，统一用编排器规划与断点续传执行：

```bash
python3.11 -B scripts/movie.py plan /path/to/issue/production/film.json
python3.11 -B scripts/movie.py run  /path/to/issue/production/film.json --generate
```

---

## 5. 原声配乐、配音与精剪混录（Stage 04：`audio/` & `output/`）

```bash
# 1. Lyria 4 生成整轨 48kHz 无损立体声原声配乐
python3.11 -B scripts/gemini_media.py music \
  "<英文乐器、BPM、调式、分段情绪时间点、STRICTLY NO vocals>" \
  --model lyria-4 -o /path/to/issue/audio/score_lyria.wav

# 2. Gemini 3.8 Flash TTS 配音/旁白（有对白片时）
python3.11 -B scripts/gemini_media.py speech \
  "<台词正文>" \
  --model gemini-3.8-flash-tts --voice Sulafat --style "<临场表演提示>" \
  -o /path/to/issue/audio/line_01.wav

# 3. 24fps 帧级合版与 48kHz 独立无损分轨（mix / score / foley / dialogue）
#    使用 scripts/movie.py run（stems: true）或按项目精确剪点编写 production/assemble.py

# 4. 生成 4×4 全片抽帧 QA 联系表
python3.11 -B scripts/package.py qa-sheet /path/to/issue/output/master_1080p24.mp4 \
  -o /path/to/issue/output/qa_contact_sheet.jpg
```

---

## 6. 院线级 3:4 竖版海报生成（Stage 04/05：`output/cover_3x4.jpg`）

**严禁直接截单帧粗暴叠字作为最终发行海报。** 必须使用高阶图像模型（如 GPT Image `1536×2048` 3:4 或 Nano Banana 3 `3:4`）传入本期定妆角色、核心场景与关键意象参考图，整体绘制院线电影关键帧海报：

- 构图层次：大场景氛围 + 核心人物戏剧光影肖像 + 核心意象前景；
- 字体规范：匹配题材气质的主标题书法/字标 + 英文副标 + 底部极简院线演职规格栏（零个人邮箱/账号，零乱码笔画）；
- 落盘规范：原图无损保留为 `output/poster_3x4_master.png`，再用 Lanczos 导出 `1200×1600` 发行版 JPEG：

```bash
ffmpeg -v error -y -i /path/to/issue/output/poster_3x4_master.png \
  -vf "scale=1200:1600:flags=lanczos" -q:v 2 /path/to/issue/output/cover_3x4.jpg
```

生成后必须高清目检每个中文汉字笔画、人物脸型与底部英文拼写，合格后写入 `project.json` 的 `poster`、`cut.cover` 与 `delivery.cover`。

---

## 7. 母版质检与全片库校验（Stage 05：`mastered`）

```bash
# 1. 零解码错误 + 帧数/帧率 + EBU R128 响度校验
ffmpeg -v error -xerror -i /path/to/issue/output/master_1080p24.mp4 -f null -
ffprobe -v error -count_frames -show_entries stream=codec_name,width,height,avg_frame_rate,nb_read_frames,duration,sample_rate,channels -of json /path/to/issue/output/master_1080p24.mp4
ffmpeg -hide_banner -nostats -i /path/to/issue/output/master_1080p24.mp4 -map 0:a:0 -af ebur128=peak=true -f null -

# 2. 更新 project.json（delivery.specs / delivery.ledger / issue.status = "mastered"）后跑全库校验
python3.11 -B scripts/validate_issue.py /path/to/films
```
