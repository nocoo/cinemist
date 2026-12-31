# 双模式与五关交互式 HTML 审片工作台

`movie-maker` 支持 **自动模式（`auto`）** 与 **半自动审片模式（`semi-auto`）**。用户未明确指定时，优先确认想走哪种模式；精细剧情片与商业发布片默认推荐 `semi-auto`。

---

## 1. 模式对比与触发规则

| 维度 | 自动模式（`auto`） | 半自动模式（`semi-auto`） |
|---|---|---|
| 典型指令 | 「直接拍完」「一步到位」「自动跑通」「先出完整样片」 | 「半自动」「每步让我确认」「先出 HTML 分镜」「逐镜审片」 |
| 中间确认 | Agent 自主逐镜目检并自动重抽问题镜 | **每过一关生成独立 HTML 工作台**，用户审阅并一键复制反馈后再推进 |
| 成本控制 | 先试第 1 镜核算余额，异常及时止损 | 先锁分镜 → 再锁母图 → 再锁动态样片 → 最后精剪升清，最大程度避免返工浪费 |

---

## 2. 半自动模式 5 道 HTML 审片关卡

每道关卡由 `scripts/review.py` 从项目目录的 `project.json` 生成单个零依赖 HTML 文件（深/浅哑光切换、草稿自动存 `localStorage`、全屏灯箱看图、视频连续串播与单轨试听），直接发文件路径给用户打开即可。

### Stage 01 · 故事、剧本与分镜（`storyboard`）

```bash
python3.11 -B scripts/review.py storyboard <project>/project.json -o <project>/review/01_storyboard.html
```

- **展示内容**：故事 logline / 人物变化、全局色板锚点（含色块预览）、目标片长/画幅/模型组合、声音与配乐设计、逐镜分镜卡片（镜号、时长、景别、运镜、画面动作、光影氛围、声音/台词、参考图列表）。
- **用户操作**：可直接在卡片输入框内改写任何一场的时长、景别、运镜、画面、光影或声音，选择 `通过 / 需修改 / 删除 / 待定`，点击右上角 **「一键复制审阅反馈」** 贴回对话。
- **Agent 动作**：按反馈修改 `project.json` 对应字段；若有大改可刷新 `01_storyboard.html` 二次确认，否则进入 Stage 02。

### Stage 02 · 母图与分镜定妆图（`keyframes`）

```bash
python3.11 -B scripts/review.py keyframes <project>/project.json -o <project>/review/02_keyframes.html
```

- **展示内容**：Layer 1 全部角色三视图、换装多状态派生图、空景锚点图与高难首尾关键帧（如手写汉字/微距道具），每张图附模型标签、参考链、可折叠提示词，点击图片进入全屏灯箱。
- **用户操作**：逐张审阅骨相、服化道、色系与字形，标记 `通过 / 微调重绘 / 换构图 / 待定` 并写修改说明，一键复制反馈。
- **Agent 动作**：**只重绘被标为需修改的资产**（保留已通过母图），更新 `project.json` 并刷新 `02_keyframes.html` 直到全部母图通过。

### Stage 03 · 分镜动态样片（`clips`）

```bash
python3.11 -B scripts/review.py clips <project>/project.json -o <project>/review/03_clips.html
```

- **展示内容**：顶部提供 **「全片连续串播预览（Play All）」** 播放器（自动从第 1 镜播到最后一镜），下方逐镜嵌入 `<video controls>`、分镜描述，以及可编辑的 `trim_start`、`trim_end`、`xfade_after` 剪辑参数。
- **用户操作**：先连续串播看全片节奏与接镜，再逐镜查人物漂移、动作、发音/拟音，标记 `通过 / 改剪点 / 重抽镜头 / 调音效` 并直接填新剪点，一键复制反馈。
- **Agent 动作**：仅重抽标为 `重抽镜头` 的单镜、应用新剪点与音效修正，刷新 `03_clips.html` 复核。

### Stage 04 · 精剪、配乐与包装总审（`cut`）

```bash
python3.11 -B scripts/review.py cut <project>/project.json -o <project>/review/04_roughcut.html
```

- **展示内容**：精剪/母带 `<video controls>` 成片、**独立无损音频分轨试听区**（`mix` / `score` / `foley` / `dialogue` / `narration`）、3:4 海报封面大图与全片 4×4 QA 联系表，以及 `ffprobe` / EBU R128 实测指标。
- **用户操作**：常速通看全片、单听纯配乐与纯环境音、核对封面裁切与尾卡，标记 `锁定母带 / 局部重剪 / 调配乐混音 / 换封面/尾卡` 并一键复制反馈。
- **Agent 动作**：按反馈微调混音、剪点、封面帧或片尾卡，再重压成片。

### Stage 05 · 高清母带与归档交付（`delivery`）

```bash
python3.11 -B scripts/review.py delivery <project>/project.json -o <project>/review/05_delivery.html
```

- **展示内容**：最终 1080p/4K 母带成片、定稿 3:4 封面、全片 QA 联系表、完整音视频技术校验标签与模型消耗摘要（对外分享时请传 `--inline-images` 嵌入静态图，并确保不含个人账号信息）。

---

## 3. 处理用户贴回的结构化反馈

用户点击「一键复制审阅反馈」后，会贴回类似如下格式：

```markdown
# Re: 绿衣女 · Stage 02 (keyframes)

## 已通过（9 项）
CHAR_01_SCHOLAR, CHAR_02_MAIDEN, SCENE_01_TEMPLE_EXT, ...

## 需修改 / 处理（1 项）
- **KEY_12B_XIE_WRITING** [微调重绘]
  说明：宣纸上的“谢”字再歪斜古朴一点，绿蜂位置往右下移一毫米

## 整体意见
其余全部满意，重绘完这张直接进入 Stage 03 拍动态视频。
```

Agent 处理原则：
1. **已通过项严禁重抽或改动**，保持原文件与检查点不变；
2. 逐条执行「需修改 / 处理」中的明确改动（Stage 01 的字段级改写直接同步回 `project.json`；Stage 02/03 只针对点名 ID 重跑）；
3. 若用户在「整体意见」中授权“修完直接进下一关”，修完自检达标后立即推进下一关并生成对应 HTML；否则刷新本关 HTML 供复核。

---

## 4. `project.json` 结构速查（供 `review.py` 读取）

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
    "specs": { "分辨率": "1920x1080", "帧率": "24 fps", "响度": "-14.0 LUFS" },
    "stems": [
      { "id": "mix", "label": "总混音 (mix.wav)", "file": "05_output/stems/mix.wav" },
      { "id": "score", "label": "配乐轨 (score.wav)", "file": "05_output/stems/score.wav" },
      { "id": "foley", "label": "拟音轨 (foley.wav)", "file": "05_output/stems/foley.wav" }
    ]
  }
}
```
