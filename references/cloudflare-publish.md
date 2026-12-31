# Cloudflare R2 + D1 + Workers 手动发布指南（经 `cf` CLI）

本指南说明如何把 **Cinemist（烟影）** 多期剧目放映厅与 DI 审片室（`studio/`）和独立片库（`<films-library>/`）手动发布到 Cloudflare 三层架构：

- **重媒体（R2 + CDN）**：关键帧、定妆母图、试音 WAV、样片 MP4、成片母版、分轨 WAV、海报、抽帧表 → **Cloudflare R2**，经绑定的公共 CDN 域名直连，原生支持视频 `HTTP Range` 拖动。
- **多期目录与分期元数据（D1）**：每期编译后的剧目摘要与完整分镜/素材详情（含 R2 CDN URL）存入 **Cloudflare D1**（`issues` 表，SQL 迁移见 `studio/migrations/0001_init.sql`）。新增期数时只需增量写入 R2 + D1，**无需把几十期 JSON 打包进 Worker 静态资源**，也为后续多人协同评审/评论表留出天然扩展位。
- **前端 SPA + Edge API（Workers + Static Assets）**：`studio` Vite 7 产物由 Static Assets 静态直出，`worker/index.ts` 通过 `env.DB` 提供 `/api/health`、`/api/catalog.json`、`/api/issues/:id.json`。默认**公开无登录保护**（不绑定 Cloudflare Access）。

---

## 一、四类自动分类规则（`scripts/publish_cf.py`）

发布前脚本自动运行 `validate_issue.py` 做全库体检，再按每期 `project.json` 自动分类：

| 去向 | 自动匹配的资产范围 | 说明 |
|---|---|---|
| **1. 上传 R2（CDN 托管 + 视网膜多规格 WebP）** | `project.json` 实际引用的原图/视频/音频 + 自动生成的视网膜级 `-sharp_yuv` WebP 派生图（`_thumbs/*__w480.webp` 供左侧栏/参考小图/分镜表；`_thumbs/*__w1200.webp` 供 3:4 院线海报全原寸视网膜展示；`_thumbs/*__w2560.webp` 供全屏 16:9 监看台/图墙/4×4 QA 表，不降采样 1536p/1080p/2.5K 原图；灯箱点击直出原图） | R2 Key 为 `<prefix>/<issueId>/<relPath>`；派生图缓存于 `<library>/.thumb-cache/` 不污染单期目录；SHA-256 增量跳传 + 失败自动重试；URL 自动带 `?v=<sha256[:8]>` |
| **2. 写入 D1（SQLite）** | 自动运行 `cf d1 migrations apply` + 按期 `UPSERT` 到 `issues` 表（含 `sort_num` 排序索引、`summary_json`、`detail_json`、`content_sha256`） | 按 `content_sha256` 增量跳写；某期有新媒体或改文案时自动重新 upsert；默认不删远端旧行（显式传 `--prune-d1` 才清理） |
| **3. 部署 Worker（SPA + 只读 API）** | Vite 静态产物（`index.html`、`assets/*.{js,css}`）+ `worker/index.ts`（`runWorkerFirst: ["/api/*"]` + `DB` D1 绑定 + Logs/Traces Observability） | Worker 仅允许 `GET/HEAD`（写入一律 `405`），不写入 D1/R2；访问者可在浏览器本地自由试用编辑/签核并复制 Markdown 到剪贴板 |
| **4. 仅留本地（自动排除）** | `production/**`、`audio/**`、`output/poster_3x4_master.png`、未引用废片、`project.json` 源文件、`.DS_Store` / `__pycache__` | 不占 R2、不暴露过程脚本与中间原轨 |

---

## 二、片库本地发布配置（`.cf-publish.json`）

在你的片库根目录（如 `<films-library>/.cf-publish.json`，切勿提交至公开仓库）放置发布配置，之后所有命令自动读取：

```json
{
  "worker_name": "cinemist",
  "domain": "studio.example.com",
  "r2_bucket": "cinemist",
  "cdn_base": "https://cdn.example.com",
  "r2_prefix": "films",
  "d1_name": "cinemist",
  "d1_id": "<your-d1-uuid>",
  "only_mastered": true,
  "access_protection": false
}
```

命令行随时可用 `--worker-name`、`--domain`、`--bucket`、`--cdn-base`、`--prefix`、`--d1-name`、`--d1-id`、`--only-mastered` / `--include-wip` 覆盖。开启 `only_mastered: true` 后，本地正在制作中的 WIP 期数（`issue.status != "mastered"`）会被自动跳过，不会推送到线上。

---

## 三、手动发布标准流程（经 `cf` CLI）

> 严格遵循「先质检 + 先预演 + 人工确认后再线上发布」铁律。脚本统一调用 `studio/node_modules/.bin/cf`。

### 1. 首次准备（一次性）

```bash
cd studio && bun install && cd ..
studio/node_modules/.bin/cf --version
studio/node_modules/.bin/cf auth status

# 若尚未创建 D1 数据库，先创建并把返回的 uuid 填入 .cf-publish.json 的 d1_id
studio/node_modules/.bin/cf d1 create --name cinemist
```

### 2. 预演分类、D1 迁移检查与 Build Output v1（零远端写入）

```bash
python3.11 -B scripts/publish_cf.py /path/to/films --dry-run
```

该命令自动完成：`validate_issue.py` 全库体检 → 打印 R2 / D1 / Worker / 本地排除四表 → `cf d1 migrations list` → `cf build --mode production` + 核验 Build Output v1（含 `env.DB` 与 `domains`）→ `cf deploy --prebuilt --dry-run --mode production`。

### 3. 人工确认后执行正式发布

```bash
python3.11 -B scripts/publish_cf.py /path/to/films
```

按需局部开关：
- **仅新加一期内容（前端 UI 没改）**：`python3.11 -B scripts/publish_cf.py /path/to/films --skip-worker`（只传新期 R2 + 写 D1，线上立即可见！）
- **仅改了前端 UI 或 Worker 代码（媒体与数据未变）**：`python3.11 -B scripts/publish_cf.py /path/to/films --skip-r2 --skip-d1`
- **强制重传 R2 / 强制重刷 D1**：`--force-r2` / `--force-d1`
- **仅发布已成片期数 / 临时包含制作中期数**：`--only-mastered` / `--include-wip`
- **删除 D1 中已从本地移除的期数**：`--prune-d1`

### 4. 线上冒烟验收

```bash
curl -sf https://<your-domain>/api/health
curl -sf https://<your-domain>/api/catalog.json | head -c 400
curl -sI https://<your-cdn>/films/<issueId>/output/cover_3x4.jpg
curl -sI -H "Range: bytes=0-1023" https://<your-cdn>/films/<issueId>/output/<master>.mp4
```

---

## 四、本地 `workerd` + 本地 SQLite D1 验证

```bash
cd studio
PERSIST=$(mktemp -d)
CI=1 node_modules/.bin/cf d1 migrations apply 00000000-0000-4000-8000-000000000001 \
  --dir migrations --local --persist-to "$PERSIST"
CF_PERSIST_PATH="$PERSIST" node_modules/.bin/cf dev --mode test -- --host 127.0.0.1 --port 8788 --strictPort
```
