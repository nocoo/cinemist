# 表演、配乐与声音剪辑

## 先做一条能听懂的故事

合上画面，先用耳朵走一遍全片：开场的氛围或催促、转折前的骤静、最揪心的微响或台词、结尾的余韵。分清现场人物、设备另一端、旁白、环境拟音与配乐五个听觉位置。

- 无对白纯视听短片中，**环境拟音 + 留白配乐就是叙事本身**：刻意放大关键微响（翻书沙沙、风吹窗纸、烛火噼啪、急促脚步、虫翅振颤），在转折点撤掉音乐留出一两秒寂静，比堆满乐器更有穿透力。
- 有对白/旁白短片中，对白演出压力，旁白补足陌生观众缺少的背景，音乐给关键台词让路。

## 角色声线卡与中文多音字排雷

### 1. Gemini 3.8 Flash TTS 角色选角与逐句导演

在 `cast` 里为每位角色固定 `voice` 和基础 `style`（年龄段、音区、语速、口音、专名读法），单句 `style` 只写此刻的临场意图、重音词和气口，`text` 只放要念出来的字。

| 角色类型 | 可选参考音色 | 表演方向要点 |
|---|---|---|
| 温暖旁白 | `Sulafat` / `Charon` | 贴近话筒、克制沉稳、留出意群呼吸停顿 |
| 紧张/年轻主角 | `Puck` / `Leda` | 轻气声、语速随压力收紧，结尾转松弛 |
| 冷静决策者 | `Kore` / `Gacrux` | 音区偏低、吐字干脆、关键数字重读清晰 |

### 2. 中文原生口型对白（Omni 1.2 Flash）防翻车铁律

当使用原生音画同出视频模型让角色直接开口演戏时，**写剧本阶段就必须物理排雷**：

- **高危多音字黑名单（直接换零歧义同义词）**：
  - `降 (xiáng/jiàng)` → 改为 `归顺` / `屈膝`
  - 古风句尾 `了 (le/liǎo)` → 极易被唱读成 `liǎo`，直接删尾字（如「报国至此！」）
  - 其余高危字：`长 (zhǎng/cháng)`、`朝 (cháo/zhāo)`、`重 (zhòng/chóng)`、`行 (xíng/háng)`、`燕 (yān/yàn)`、`单 (chán/dān)`。
- **哭喊/激动台词防吞字**：单句严格控在 **8–12 字**，避开 `s/z/zh/sh` 连续紧挨（如 `宋最`），优先开口元音字。
- **跨镜声线锁定（VOICE LOCK）**：同一角色在所有对白镜末尾粘贴完全一致的英文声线描述（年龄、音质、情绪基调），避免切镜变声。
- **强制听审门禁**：每幕出片必须带声听审（或进 Stage 03 HTML 逐镜试听），一字错读当场单镜重抽。

## 空间、拟音与绝对禁 BGM 铁律

1. **所有视频生成提示词严禁带 BGM**：末尾必须写死 `STRICTLY NO background music, NO musical instruments, NO singing`，只允许模型生成真实环境声与拟音（风声、火苗、脚步、衣料、水声、虫鸣）。每段视频自带碎片音乐在剪辑时必然咔咔乱断。
2. **保护并塑造现场拟音**：如果原片环境声干净，保留并通过每镜增益平衡；原片混入不需要的杂音时把该镜 `sound` 设为 `0`，另铺干净的 `ambience` 和 `foley` 音轨。
3. **动作声按接触帧对齐**：24 fps、48 kHz 下每帧 2,000 采样，`at = (shot_start_frame + local_frame) / 24`。让同一种声音道具在片头和片尾形成呼应。

## Lyria 4 真配乐与台词窗精确闪避

给 **Lyria 4** 写明器乐编制、禁止乐器（如无鼓/无现代合成器）、目标时长、速度、调式、段落时间点转折与留白：

> A 90-second traditional Chinese classical cinematic film score, strictly instrumental, acoustic solo guqin zither and breathy bamboo xiao flute only, 60 BPM, D minor pentatonic, minimalist sparse negative space leaving room for ambient sound effects. 0-20s: eerie midnight stillness with solitary deep guqin plucks. 20-36s: tender breathy bamboo xiao enters gently over warm guqin. 36-54s: sudden hushed pause followed by tense muted low pulses. 54-68s: fragile high harmonics and suspense. 68-90s: compassionate warm resolution fading on one lingering harmonic into silence. Strictly NO drums, NO vocals, NO modern synthesizers.

- **台词时间窗精准闪避（绝不按原声波形盲压）**：大风雪、海浪、战场底噪的 RMS 往往不小，按视频原声自动闪避会把高潮配乐误压扁。有对白/旁白时，仅在真实说话时间窗 `[start - 0.25s, end + 0.30s]` 平滑压低配乐约 6–8 dB，无声重场与尾卡立刻推满。
- **长片多波段防疲劳**：超过 110 秒的短片在中段主动安排一段安静的独奏/环境音呼吸谷，让终局高潮更有爆发力。

## 五分轨混音与响度验收

`stems: true` 导出零点对齐的五条 48 kHz 双声道浮点 WAV（`dialogue` / `narration` / `score` / `ambience` / `foley`）与限幅后的 24-bit `mix.wav`。半自动模式下会在 Stage 04 HTML 自动展示单轨试听面板。

```bash
ffmpeg -hide_banner -nostats -i movie.mp4 -map 0:a:0 -af ebur128=peak=true:framelog=verbose -f null -
```

成片目标响度按发行渠道定在 `-16.0` 至 `-13.5 LUFS`、真峰 `≤ -1.0 dBTP`。交付前闭眼完整听一遍，确认无爆音、无底噪断层、无音乐盖词、无片尾截断。
