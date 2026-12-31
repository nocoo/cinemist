
## 2026-12-31 · 03 角色音色试听台无法播放（`bindStageMediaEvents` 误粘贴递归）

- **现象**：进入 `03 角色音色` 审片控制台时，页面抛出 `RangeError: Maximum call stack size exceeded`，音频播放控件无法绑定事件与播放。
- **根因**：[studio/src/main.ts](studio/src/main.ts) 的 `bindStageMediaEvents()` 中误残留了 `patchSelection()` 的 `casting` DOM 重绘片段，内部递归调用 `bindStageMediaEvents()` 并提前 `return`。
- **修复与防复发**：移除 `bindStageMediaEvents()` 内多余的 `casting` 重绘代码，并实测真浏览器加载 `03 角色音色`、切换角色与播放 WAV（零异常、`readyState === 4`、`paused === false`）。
