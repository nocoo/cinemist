# 双模式、多期隔离规范与轻量 Vite 动态 DI 审片室

`movie-maker` 支持 **自动模式（`auto`）** 与 **半自动审片模式（`semi-auto`）**。全部期数由同一个轻量 **Vite DI 审片室（`studio/`）** 驱动，绝不为每期单独手写 HTML 模板；只要按规范产出一份独立目录的 `project.json` 与隔离媒体资源，外层「剧目放映厅」与内层五大审片工序即可自动生成、完全一致。

---

## 1. 多期目录隔离规范

```text
<films-library>/                    # 片库根目录（例如 ~/workspace/references/films/）
├── 001-lvyinv/                     # 第 01 期（完全自包含）
│   ├── project.json                # 本期唯一数据源（Schema v1.0）
│   ├── keyframes/                  # 01B 逐镜分镜关键帧（文字分镜确认后生成 16:9 画面）
│   ├── assets/                     # 02 视觉定调母图与关键帧锚点
│   ├── voices/                     # 03 角色音色试音样条 WAV（无对白期数留空）
│   ├── clips/                      # 04 每日样片视频
│   ├── audio/                      # 原始配乐 / TTS 音频
│   ├── output/                     # 04/05 成品（master.mp4、poster_3x4_master.png、cover_3x4.jpg、qa_contact_sheet.jpg、stems/）
│   └── production/                 # film.json、构建脚本与中间清单
└── 002-next-story/                 # 第 02 期（独立命名、零跨期路径引用）
    ├── project.json
    ├── assets/
    ├── clips/
    ├── audio/
    └── output/
```

**隔离铁律**：
1. `project.json` 中所有文件路径必须是相对本期目录的 POSIX 相对路径（如 `output/cover_3x4.jpg`、`assets/CHAR_01.jpg`），严禁出现 `/` 开头绝对路径、`~` 或 `..` 跨目录跳转。
2. 服务端按 `/media/<issueId>/<relPath>` 分期隔离挂载，第 01 期无法读取第 02 期的任何文件。
3. 严禁在 `project.json` 中写入个人邮箱、本机用户路径或 API Key。

---

## 2. `project.json` Schema v1.0 完整契约（每期必备信息）

```json
{
  "schema_version": "1.0",
  "id": "001-lvyinv",
  "title": "绿衣女",
  "english_title": "THE EMERALD MAIDEN",
  "issue": {
    "number": "01",
    "date": "2026-12-31",
    "status": "mastered",
    "tags": ["聊斋志异", "无对白", "东方志怪", "24FPS"]
  },
  "mode": "semi-auto",
  "logline": "一句话核心戏剧变化与故事梗概",
  "duration_target": "90s (1:30)",
  "aspect": "16:9",
  "fps": 24,
  "dialogue_mode": "无对白 · 纯视听叙事",
  "continuity": "全局影像质感、35mm 胶片颗粒、光影反差与构图约束",
  "sound_design": "配乐乐器走向与关键环境拟音设计",
  "poster": "output/cover_3x4.jpg",
  "modules": {
    "storyboard_keyframes": true,
    "lookdev": true,
    "voice_casting": true,
    "music_score": true,
    "theatrical_poster": true,
    "stems": true
  },
  "models": {
    "image": "Nano Banana 3",
    "poster": "GPT Image",
    "video": "Gemini Omni 1.2 Flash",
    "speech": "Gemini 3.8 Flash TTS",
    "music": "Lyria 4"
  },
  "palette": [
    { "name": "冷青夜色", "hex": "#1A2634" },
    { "name": "暖黄烛光", "hex": "#E8A856" },
    { "name": "翡翠绿焦点", "hex": "#2E8B57" }
  ],
  "hero_props": [
    {
      "id": "PROP_DESK",
      "name": "古寺书案",
      "dimensions": "150cm 宽 × 75cm 深 × 78cm 高，明式素面直腿长方条案",
      "style_spec": "Weathered dark chestnut elm Ming-style rectangular desk (~150x75x78cm), straight square legs, matte grain; fixed tabletop layout: bronze candlestick left, stone inkstone center-left, white Xuan paper center-right."
    }
  ],
  "cast": [
    {
      "id": "VOICE_NARRATOR",
      "character": "旁白 / 讲述者",
      "role": "全片沉稳文学旁白",
      "delivery_mode": "tts",
      "model": "Gemini 3.8 Flash TTS",
      "voice": "Sulafat",
      "style": "Warm restrained baritone narrator, measured poetic cadence.",
      "voice_lock": "Calm mature Chinese male narrator, warm close-mic timbre.",
      "avatar_asset": "CHAR_01_SCHOLAR",
      "sample_text": "深山古刹，夜雨微寒，唯有一盏孤灯未灭。",
      "sample_audio": "voices/VOICE_NARRATOR_audition.wav",
      "polyphone_checked": true
    }
  ],
  "assets": [
    {
      "id": "CHAR_01_SCHOLAR",
      "role": "书生三视图",
      "model": "Nano Banana 3",
      "aspect": "16:9",
      "file": "assets/CHAR_01_SCHOLAR.jpg",
      "refs": [],
      "prompt": "..."
    }
  ],
  "shots": [
    {
      "id": "SHOT_01",
      "scene": "破败古寺孤灯",
      "timecode": "0:00-0:07",
      "duration": 7,
      "mode": "i2v",
      "shot_size": "大远景",
      "camera": "缓慢推进 (Dolly In)",
      "action": "...",
      "lighting": "...",
      "audio": "...",
      "refs": ["SCENE_01_TEMPLE_EXT"],
      "keyframe": "keyframes/KF_SHOT_01.jpg",
      "clip": "clips/SHOT_01.mp4",
      "trim_start": 0.05,
      "trim_end": 6.95,
      "xfade_after": 0.35
    }
  ],
  "cut": {
    "video": "output/lvyinv_1080p24_master.mp4",
    "cover": "output/cover_3x4.jpg",
    "qa_sheet": "output/qa_contact_sheet.jpg",
    "specs": {
      "RESOLUTION": "1920×1080",
      "FRAME RATE": "24.000 FPS (2,161 F)",
      "RUNTIME": "01:30.04",
      "LOUDNESS": "-13.1 LUFS / -0.9 dBFS"
    },
    "stems": [
      { "id": "mix", "label": "总混音母带 · mix.wav", "file": "output/stems/mix.wav" },
      { "id": "score", "label": "原声配乐轨 · score.wav", "file": "output/stems/score.wav" },
      { "id": "foley", "label": "纯净拟音轨 · foley.wav", "file": "output/stems/foley.wav" }
    ]
  },
  "delivery": {
    "video": "output/lvyinv_1080p24_master.mp4",
    "cover": "output/cover_3x4.jpg",
    "qa_sheet": "output/qa_contact_sheet.jpg",
    "specs": {
      "MASTER": "1920×1080 H.264 High@4.1",
      "CADENCE": "24.000 FPS · 2,161 FRAMES",
      "AUDIO": "48 kHz AAC 256k · -13.1 LUFS",
      "DECODE": "ZERO ERRORS (ffmpeg -xerror)"
    },
    "ledger": {
      "院线海报 (GPT Image)": "1 张 3:4 (1536×2048 原图 + 1200×1600 发行版)",
      "母图生成 (Nano Banana 3)": "10 张 2K",
      "视频拍摄 (Omni 1.2 Flash)": "15 次 99s",
      "原声配乐 (Lyria 4)": "1 次调用 (88.92s WAV)"
    }
  }
}
```

### `issue.status` 枚举与校验门禁联动

| 状态值 | 含义 | `validate_issue.py` 强制要求的落地媒体 |
|---|---|---|
| `preprod` | 01 剧作筹备中 | 仅校验 JSON 结构与 `shots` 完备性 |
| `lookdev` | 02 视觉定调中 | 额外强制全部 `assets[].file` 存在且可解码 |
| `casting` | 03 角色音色定角中 | 额外强制全部 `cast[].sample_audio` 存在且含有效音频轨 |
| `dailies` | 04 每日样片拍摄中 | 额外强制全部 `shots[].clip` 存在且含有效视频轨 |
| `mixing` | 05 精剪与混录中 | 额外强制 `poster`（3:4 竖版）、`cut.video`、`cut.qa_sheet`、`cut.stems` 存在且可解码 |
| `mastered` | 06 母版已成片交付 | 全链路资产 + 3:4 院线海报 + 24fps 成片 + 48kHz 分轨全部校验通过 |

---

## 3. 院线级 3:4 竖版海报规范

外层「剧目放映厅」以 3:4 竖版海报作为每期视觉门面，禁止用单帧截图粗暴叠字应付：
- **构图与角色一致**：以高阶生图模型（如 GPT Image `1536×2048` 3:4）传入本期定妆角色、主场景与核心意象母图做多图层院线级构图。
- **排版气质**：片名采用匹配影片气韵的书法或电影级字标 + 英文副标 + 极简底部演职规格栏，零廉价霓虹滤镜、零乱码笔画，出图后必须人工/视觉工具高清目检。
- **落盘**：原图 PNG 无损留存（`output/poster_3x4_master.png`），另导 `1200×1600` 高质量 JPEG（`output/cover_3x4.jpg`）写入 `project.json` 的 `poster`、`cut.cover` 与 `delivery.cover`。

---

## 4. 校验脚本与动态放映厅命令

```bash
# 校验整个片库（检查每期 JSON 结构、跨引用、目录隔离、ffprobe 媒体解码与隐私）
python3.11 -B scripts/validate_issue.py /path/to/films

# 校验单期并输出机器可读 JSON 报告
python3.11 -B scripts/validate_issue.py /path/to/films/001-lvyinv --json

# 仅校验 JSON 模板结构（不含大体积视频的示例目录）
python3.11 -B scripts/validate_issue.py examples/lvyinv-90s --skip-media

# 启动多期剧目放映厅并打开 Google Chrome（支持 HMR 自动热更新）
python3.11 -B scripts/review.py /path/to/films --open
```

---

## 5. 六大影视制片工序与修改单回传

在放映厅点击任意期的 3:4 海报（或卡片上的工序快捷按钮），即进入该期的统一满屏 DI 审片室（顶部左上角随时点击 **「← 片目大厅」** 切回多期总览）：

1. **01 剧作与分镜（`#/.../script`）**：严格遵循 **「先文字分镜确认（01A）→ 再逐镜生图作为 Keyframe（01B）」** 两步法；默认满屏三栏「分镜监看台」（可切「图文分镜墙 / 分镜表」），`↑/↓` 切镜、`←/→` 切工序，判定项：`定稿 / 修改脚本 / 删减镜头 / 待议`。
2. **02 视觉定调（`#/.../lookdev`）**：`定妆通过 / 局部精修 / 重定构图 / 待定`，满屏三栏监看台 + `2.39:1` 光学辅助线 + 全屏灯箱 + 图墙全览。
3. **03 角色音色（`#/.../casting`）**：`定角锁定 / 微调语气 / 更换声线 / 待定`，满屏三栏音色试听台（左角色声线表、中人物定妆与试音台词/WAV 播放器、右可编辑音色/语气/`voice_lock` 参数栏），支持切换「声线对照墙」横向试听对比；无对白纯视听期数自动显示「免配」并跳过。
4. **04 每日样片（`#/.../dailies`）**：`样片过检 / 微调剪点 / 退回重拍 / 修正拟音`，比例光学时间轴连续串播 + Keyframe 与定妆母图对照 + `IN / OUT / XFADE` 剪点微调，`↑/↓` 切镜、`←/→` 步进 `1s`（`Shift+←/→` 逐帧 `1/24s`）。
5. **05 精剪与混录（`#/.../mixing`）**：`锁定精剪 / 调整剪辑 / 重混音轨 / 重制物料`，24fps 成片监看 + 无损分轨互斥独奏监听 + 院线海报/4×4 抽帧检视。
6. **06 母版交付（`#/.../mastering`）**：`签核发行 / 退回修订`，技术质检表、制片台账与最终发行海报/联系表展示。

用户点击 **「复制本阶段修改单」** 或 **「导出全流程审片单」** 后贴回对话，Agent 严禁改动已签核项，仅针对标为修订/重拍的条目返工，并在更新磁盘后跑 `validate_issue.py`（浏览器通过 HMR 自动热刷新）。
