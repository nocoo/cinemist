# Cloudflare R2 + Workers 手动发布指南（无 D1 / 经 `cf` CLI）

本指南说明如何把 Movie Maker 多期剧目放映厅与 DI 审片室（`studio/`）和独立片库（`<films-library>/`）手动发布到 Cloudflare：

- **前端 SPA + 目录清单** → **Cloudflare Workers Static Assets**（Edge 静态直出，零冷启动）
- **重媒体文件（关键帧、定妆母图、试音 WAV、样片 MP4、成片母版、分轨 WAV、海报、抽帧表）** → **Cloudflare R2**（经绑定好的公共 CDN 域名直连，原生支持视频 `HTTP Range` 拖动）
- **数据库（D1）** → **不需要（零 D1）**。审片签核与批注在观众浏览器 `localStorage` 本地持久化并一键导出 Markdown；片库目录与分期详情在构建期预编译为静态 `/api/catalog.json` 与 `/api/issues/<id>.json` 随 Worker 静态资产一起发布，零数据库运维成本与延迟。（仅当未来需要多人云端协同评审/后台落库时，才需要按需新增 D1。）
- **访问控制** → **默认公开无登录保护**（`cloudflare.config.ts` 不配置 Cloudflare Access）。

---

## 一、自动分类规则（脚本 `scripts/publish_cf.py` 自动判定）

`scripts/publish_cf.py` 基于每期 `project.json` 做**清单驱动分类**，自动决定每个文件的去向，杜绝误传或漏传：

| 去向 | 自动匹配的资产范围 | 说明 |
|---|---|---|
| **上传 R2（CDN 托管）** | `project.json` 实际引用的 `keyframes/*`、`assets/*`、`voices/*`、`clips/*`、`output/cover_3x4.jpg`、`output/qa_contact_sheet.jpg`、`output/*.mp4`、`output/stems/*.wav` | R2 Key 为 `<prefix>/<issueId>/<relPath>`；单文件校验 `<= 300 MB`；按 SHA-256 增量去重（未变更自动跳过）；URL 自动附加 `?v=<sha256[:8]>` 防止 CDN 脏缓存 |
| **部署 Worker（Edge 静态资产）** | `studio` Vite 产物（`index.html`、`assets/*.{js,css}`）+ 预编译 `/api/catalog.json`、`/api/issues/<issueId>.json` + 极简 `worker/index.ts`（`GET /api/health`） | 总包通常 `< 200 KB`；`runWorkerFirst: ["/api/health"]`，所有页面与 JSON 走静态边沿直出；`observability` 同时开启 Logs 与 Traces |
| **仅留本地（自动排除，不上传）** | `production/**`（过程脚本/配置）、`audio/**`（未混音原轨）、`output/poster_3x4_master.png`（无损归档母版）、未被引用的重拍废片、`project.json` 源文件、`.DS_Store` / `__pycache__` | 既不占 R2 空间，也不暴露本地制作脚本与中间文件 |

---

## 二、片库本地发布配置（`.cf-publish.json`）

在你的片库根目录（如 `<films-library>/.cf-publish.json`，切勿提交至公开仓库）放置发布配置，之后所有命令自动读取，无需手敲参数：

```json
{
  "worker_name": "movie-maker",
  "domain": "studio.example.com",
  "r2_bucket": "movie-maker",
  "cdn_base": "https://cdn.example.com",
  "r2_prefix": "films",
  "access_protection": false,
  "d1": false
}
```

也可随时通过命令行参数覆盖：`--worker-name`、`--domain`、`--bucket`、`--cdn-base`、`--prefix`。

---

## 三、手动发布标准流程（经 `cf` CLI）

> 严格遵循「先质检 + 先预演 + 人工确认后再线上发布」铁律。脚本统一调用 `studio/node_modules/.bin/cf`（与 `studio/package.json` 精确锁定的 `cf` 版本一致）。

### 1. 首次准备（一次性）

```bash
# 安装锁定依赖（含 cf 与 @cloudflare/vite-plugin）
cd studio && bun install && cd ..

# 核对 cf 登录态与版本
studio/node_modules/.bin/cf --version
studio/node_modules/.bin/cf auth status
```

确保目标 R2 Bucket 与公共 CDN 自定义域名已处于 `active` 状态，且目标 Worker 自定义域名所属 Zone 在当前 Cloudflare 账户下。

### 2. 预演分类、构建与部署检查（零远端写入）

```bash
python3.11 -B scripts/publish_cf.py /path/to/films --dry-run
```

该命令依次自动完成：
1. 调用 `validate_issue.py` 对片库做全量 Schema v1.0、目录隔离与 `ffprobe` 媒体体检（任一报错即中止）；
2. 打印 **R2 上传清单（含增量跳过统计）/ Worker 静态资产清单 / 本地排除清单**；
3. 生成临时 `studio/public/api/{catalog.json,issues/*.json}`（所有媒体路径改写为 `<cdn_base>/<prefix>/<issueId>/<relPath>?v=<sha8>`）；
4. 执行 `cf build --mode production` 并核验 Build Output v1（`.cloudflare/output/v1/workers/default/{worker.config.json,bundle/index.js,assets/...}`）；
5. 执行 `cf deploy --prebuilt --dry-run --mode production` 校验配置与路由；
6. 清理临时 `studio/public/api/` 目录，保持仓库工作区干净。

### 3. 人工确认后执行正式发布

确认预演报告的 R2 增量上传列表、排除项与目标域名无误后，执行正式手动发布：

```bash
python3.11 -B scripts/publish_cf.py /path/to/films
```

常用局部发布开关：
- **仅改了前端 UI 或文案/JSON 元数据（媒体未变）**：`python3.11 -B scripts/publish_cf.py /path/to/films --skip-r2`
- **仅补传新期数重媒体到 R2（暂不发版 Worker）**：`python3.11 -B scripts/publish_cf.py /path/to/films --skip-worker`
- **忽略本地 SHA-256 缓存全量重传 R2**：`python3.11 -B scripts/publish_cf.py /path/to/films --force-r2`

### 4. 线上冒烟验收

```bash
curl -sf https://<your-domain>/api/health
curl -sf https://<your-domain>/api/catalog.json | head -c 400
curl -sI https://<your-cdn>/films/<issueId>/output/cover_3x4.jpg
```

确认 `/api/health` 返回 `{"ok":true,...}`、`/api/catalog.json` 返回最新期数列表、海报与成片视频在浏览器中可流畅拖动播放（`206 Partial Content`）。

---

## 四、本地 `workerd` 运行时验证

如需在本地用真实 Workers 运行时验证生产编译产物（不碰远端）：

```bash
python3.11 -B scripts/publish_cf.py /path/to/films --dry-run --skip-r2 --keep-staged
cd studio
MOVIE_CDN_BASE=https://cdn.example.com node_modules/.bin/cf dev --mode test -- --host 127.0.0.1 --port 8788 --strictPort
```

验证完毕后删除 `studio/public/api/` 即可。
