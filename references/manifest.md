# film.json 编排格式

## 可离线规划的完整清单示例

把清单保存为仓外 UTF-8 文件 `film.json`，执行 `python3.11 -B scripts/movie.py plan /path/to/film.json` 即可零扣费核算帧数、时间线、待生成项与预算上限。

```json
{
  "mode": "semi-auto",
  "intent": "Tell a silent 90-second tale of quiet kindness repaid under moonlight.",
  "audience": "Short-film viewers",
  "continuity": "Grounded 35mm Chinese historical cinema, cold slate-blue night (#1A2634) vs warm amber candlelight (#E8A856).",
  "aspect": "16:9",
  "output_resolution": "1080p",
  "stems": true,
  "flow": {
    "project": "your-flow-project-id",
    "profile": "default",
    "max_credits": 30,
    "agent_composer": true
  },
  "shots": [
    {
      "id": "temple",
      "scene": "Opening",
      "beat": "Slow dolly toward the lone candlelit window.",
      "seconds": 7,
      "image": { "file": "../assets/SCENE_01_TEMPLE_EXT.jpg" },
      "video": {
        "model": "omni-1.2-flash",
        "resolution": "720p",
        "duration": 7,
        "prompt": "Slow smooth dolly-in toward the misty mountain temple. STRICTLY NO background music."
      }
    },
    {
      "id": "study",
      "scene": "Study",
      "beat": "Multi-ref r2v locks scholar face and study room.",
      "seconds": 6,
      "video": {
        "model": "omni-1.2-flash",
        "resolution": "720p",
        "duration": 6,
        "refs": ["../assets/CHAR_01_SCHOLAR.jpg", "../assets/SCENE_02_STUDY_INT.jpg"],
        "prompt": "The scholar reads by candlelight beside inkstone and white Xuan paper. STRICTLY NO background music."
      }
    },
    {
      "id": "corridor_tilt",
      "scene": "Corridor",
      "beat": "Seamless tail-frame relay from previous shot.",
      "seconds": 7,
      "video": {
        "model": "omni-1.2-flash",
        "resolution": "720p",
        "duration": 7,
        "chain_from": "study",
        "refs": ["../assets/CHAR_01_SCHOLAR.jpg", "../assets/SCENE_03_CORRIDOR.jpg"],
        "prompt": "Continue seamlessly from the first frame, tilting up to reveal the spider web. STRICTLY NO background music."
      }
    },
    {
      "id": "xie_fly",
      "scene": "Finale",
      "beat": "Two-frame keyframe interpolation locks Chinese character Xie.",
      "seconds": 6,
      "image": { "file": "../assets/KEY_12B_XIE_WRITING.jpg" },
      "video": {
        "model": "omni-1.2-flash",
        "resolution": "720p",
        "duration": 6,
        "end_frame": "../assets/KEY_12B_XIE_DONE_FLY.jpg",
        "prompt": "Finish the final ink stroke of '谢', pause half a heartbeat, then lift off. STRICTLY NO background music."
      }
    }
  ],
  "music": {
    "prompt": "A 26-second minimalist solo guqin and bamboo xiao cue, 60 BPM, D minor pentatonic, strictly NO drums.",
    "model": "lyria-4",
    "gain": 0.6
  }
}
```

## 画面与生成模式

- **必填项**：`intent`、`audience`、`continuity` 与非空 `shots`。可选 `mode`（`"auto"` 或 `"semi-auto"`）、`aspect`（`"16:9"` / `"9:16"`）、`output_resolution`（`"360p"` / `"720p"` / `"1080p"`）、`stems`（`true` / `false`）。
- **每镜时长**：用正整数 `seconds` 或 `frames` 二选一；`in_frame` 从 24 fps 源片第 0 帧起算。本地路径一律相对 `film.json` 所在目录。
- **图像来源（`image`）**：
  - `{"file": "rel/path.jpg"}`：引用已有本地图；
  - `{"provider": "flow", "model": "nano3", "prompt": "...", "refs": [...]}`：经 `gflow image t2i` / `i2i` 使用 Flow 额度生成（推荐主力）；
  - `{"provider": "nano", "model": "gemini-nano-banana-3", "prompt": "...", "refs": [...]}`：无外部 `--skills` 时直连内建 `scripts/gemini_media.py`（需 `GEMINI_API_KEY`）；
  - `{"provider": "gpt", ...}`：配合 `--skills` 目录中的自定义脚本使用。
- **视频来源（`video` 搭配顶层 `flow`）**：
  - **单首帧 `i2v`**：`shot.image` + `shot.video`；
  - **首尾双帧插值 `i2v`**：`shot.image`（或 `video.chain_from`）+ `video.end_frame`（`omni-1.2-flash` 最长 10s，适合写字、精确过渡）；
  - **多参考图 `r2v`**：省略 `shot.image`，在 `video.refs` 传入参考图数组（`omni-1.2-flash` 最多 7 张，`veo-lite` 最多 3 张）；
  - **尾帧无缝接力**：设置 `"chain_from": "<earlier_shot_id>"`，执行时自动抽前镜末帧作为首位参考或起始帧；
  - **文生视频 `t2v`**：仅写 `shot.video`；
  - **Flow 新版 Composer 适配**：若账号已迁移到 `flow.google.com` 的 agent-centric composer，在顶层 `flow` 设 `"agent_composer": true`。
- **透明叠层（`overlay`）**：同画幅透明 PNG 或带 alpha 的 MOV，按 straight alpha 从镜内第 0 帧合成，用于屏幕界面、字标、竖排名牌与尾卡。

## 声音与分轨

| 写法 | 时间基准 | 音频总线 |
|---|---|---|
| 镜头 `sound` | 跟随画面入出点 | 视频原声线性增益（默认 `1`，归入 `ambience`；不需要原声设 `0`） |
| 镜头 `speech` | 镜内秒数 | `dialogue` |
| 顶层 `music` | 全片秒数 | `score`（默认 `lyria-4`） |
| 顶层 `cues[]` | 全片秒数 | 按 `bus` 进入 `dialogue` / `narration` / `score` / `ambience` / `foley` |

- `dialogue` / `narration` 支持 `text`、`speaker`（引用 `cast`）或 `voice`、`style`、`model`（默认 `gemini-3.8-flash-tts`），也可通过 `file` + `source_at` 引用现成录音。
- `plan` 输出中的 `generate` / `reuse` / `reconcile` 对应待生成、命中 SHA-256 缓存复用、中断需核对扣费。只改 `in_frame`、`frames`、`overlay`、`gain`、`at`/`end`、`fade` 或 `output_resolution` 不触发重新生成。
