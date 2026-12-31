import fs from "node:fs";
import type { IncomingMessage, ServerResponse } from "node:http";
import path from "node:path";
import type { Connect, Plugin, ViteDevServer } from "vite";

const MIME_TYPES: Record<string, string> = {
  ".aac": "audio/aac",
  ".gif": "image/gif",
  ".jpeg": "image/jpeg",
  ".jpg": "image/jpeg",
  ".json": "application/json; charset=utf-8",
  ".m4a": "audio/mp4",
  ".mov": "video/quicktime",
  ".mp3": "audio/mpeg",
  ".mp4": "video/mp4",
  ".ogg": "audio/ogg",
  ".png": "image/png",
  ".svg": "image/svg+xml",
  ".wav": "audio/wav",
  ".webm": "video/webm",
  ".webp": "image/webp",
};

export type PhaseKey =
  "script" | "lookdev" | "dailies" | "mixing" | "mastering";

export interface RawProject {
  id?: string;
  title?: string;
  mode?: string;
  logline?: string;
  intent?: string;
  duration_target?: string;
  aspect?: string;
  dialogue_mode?: string;
  continuity?: string;
  sound_design?: string;
  models?: Record<string, string>;
  palette?: Array<{ name: string; hex: string }>;
  assets?: Array<Record<string, unknown>>;
  shots?: Array<Record<string, unknown>>;
  cut?: Record<string, unknown>;
  delivery?: Record<string, unknown>;
}

export interface ProjectApiResponse {
  projectDirName: string;
  updatedAt: number;
  availability: Record<PhaseKey, boolean>;
  project: Record<string, unknown>;
}

export function resolveProjectDir(
  rawInput: string | undefined,
  fallbackDir: string,
): string {
  if (!rawInput || !rawInput.trim()) {
    return path.resolve(fallbackDir);
  }
  const abs = path.resolve(rawInput.trim());
  if (fs.existsSync(abs) && fs.statSync(abs).isFile()) {
    return path.dirname(abs);
  }
  return abs;
}

function toMediaUrl(
  rawPath: unknown,
  projectDir: string,
): { url: string; exists: boolean } {
  if (typeof rawPath !== "string" || !rawPath.trim()) {
    return { url: "", exists: false };
  }
  const realRoot = fs.realpathSync(projectDir);
  const candidate = path.isAbsolute(rawPath)
    ? rawPath
    : path.resolve(projectDir, rawPath);
  if (!fs.existsSync(candidate)) {
    return { url: "", exists: false };
  }
  const realTarget = fs.realpathSync(candidate);
  if (realTarget !== realRoot && !realTarget.startsWith(realRoot + path.sep)) {
    return { url: "", exists: false };
  }
  const rel = path
    .relative(realRoot, realTarget)
    .split(path.sep)
    .map(encodeURIComponent)
    .join("/");
  const stat = fs.statSync(realTarget);
  return { url: `/media/${rel}?v=${Math.trunc(stat.mtimeMs)}`, exists: true };
}

export function loadProjectPayload(projectDir: string): ProjectApiResponse {
  const manifestPath = path.join(projectDir, "project.json");
  if (!fs.existsSync(manifestPath)) {
    throw new Error(`project.json not found in ${projectDir}`);
  }
  const stat = fs.statSync(manifestPath);
  const raw = JSON.parse(fs.readFileSync(manifestPath, "utf-8")) as RawProject;
  const data = structuredClone(raw) as Record<string, unknown>;

  const assets = Array.isArray(data.assets)
    ? (data.assets as Array<Record<string, unknown>>)
    : [];
  const assetUrlMap = new Map<string, string>();
  let existingAssets = 0;

  for (const asset of assets) {
    const resolved = toMediaUrl(asset.file, projectDir);
    asset.src = resolved.url;
    asset.file_exists = resolved.exists;
    if (resolved.exists) existingAssets += 1;
    if (typeof asset.id === "string" && resolved.url) {
      assetUrlMap.set(asset.id, resolved.url);
    }
  }

  const shots = Array.isArray(data.shots)
    ? (data.shots as Array<Record<string, unknown>>)
    : [];
  let existingClips = 0;

  for (const shot of shots) {
    const clipRes = toMediaUrl(shot.clip, projectDir);
    const hdRes = toMediaUrl(shot.hd_clip, projectDir);
    const kfRes = toMediaUrl(shot.keyframe, projectDir);
    shot.clip_src = clipRes.url;
    shot.hd_src = hdRes.url;
    shot.keyframe_src = kfRes.url;
    if (clipRes.exists || hdRes.exists) existingClips += 1;

    const refs = Array.isArray(shot.refs) ? (shot.refs as string[]) : [];
    shot.ref_previews = refs
      .map((id) => ({ id, src: assetUrlMap.get(id) ?? "" }))
      .filter((entry) => Boolean(entry.src));
  }

  const cut = (
    data.cut && typeof data.cut === "object" ? data.cut : {}
  ) as Record<string, unknown>;
  const cutVideo = toMediaUrl(cut.video, projectDir);
  const cutCover = toMediaUrl(cut.cover, projectDir);
  const cutQa = toMediaUrl(cut.qa_sheet, projectDir);
  cut.video_src = cutVideo.url;
  cut.cover_src = cutCover.url;
  cut.qa_sheet_src = cutQa.url;
  const stems = Array.isArray(cut.stems)
    ? (cut.stems as Array<Record<string, unknown>>)
    : [];
  let existingStems = 0;
  for (const stem of stems) {
    const res = toMediaUrl(stem.file, projectDir);
    stem.src = res.url;
    stem.file_exists = res.exists;
    if (res.exists) existingStems += 1;
  }
  data.cut = cut;

  const delivery = (
    data.delivery && typeof data.delivery === "object" ? data.delivery : {}
  ) as Record<string, unknown>;
  const delVideo = toMediaUrl(delivery.video ?? cut.video, projectDir);
  const delCover = toMediaUrl(delivery.cover ?? cut.cover, projectDir);
  const delQa = toMediaUrl(delivery.qa_sheet ?? cut.qa_sheet, projectDir);
  delivery.video_src = delVideo.url;
  delivery.cover_src = delCover.url;
  delivery.qa_sheet_src = delQa.url;
  data.delivery = delivery;

  const availability: Record<PhaseKey, boolean> = {
    script: shots.length > 0 || Boolean(data.logline || data.intent),
    lookdev: assets.length > 0 || existingAssets > 0,
    dailies:
      existingClips > 0 || shots.some((s) => Boolean(s.clip || s.hd_clip)),
    mixing:
      cutVideo.exists || existingStems > 0 || cutCover.exists || cutQa.exists,
    mastering: delVideo.exists || Boolean(delivery.ledger) || cutVideo.exists,
  };

  return {
    projectDirName: path.basename(projectDir),
    updatedAt: Math.trunc(stat.mtimeMs),
    availability,
    project: data,
  };
}

function serveMediaRequest(
  projectDir: string,
  req: IncomingMessage,
  res: ServerResponse,
  next: Connect.NextFunction,
): void {
  const urlObj = new URL(req.url ?? "/", "http://127.0.0.1");
  if (!urlObj.pathname.startsWith("/media/")) {
    next();
    return;
  }

  let decodedRel: string;
  try {
    decodedRel = decodeURIComponent(urlObj.pathname.slice("/media/".length));
  } catch {
    res.statusCode = 400;
    res.end("Invalid media path");
    return;
  }

  const realRoot = fs.realpathSync(projectDir);
  const candidate = path.resolve(realRoot, decodedRel);
  if (!fs.existsSync(candidate) || !fs.statSync(candidate).isFile()) {
    res.statusCode = 404;
    res.end("Media not found");
    return;
  }
  const realTarget = fs.realpathSync(candidate);
  if (!realTarget.startsWith(realRoot + path.sep)) {
    res.statusCode = 403;
    res.end("Forbidden");
    return;
  }

  const stat = fs.statSync(realTarget);
  const ext = path.extname(realTarget).toLowerCase();
  const mime = MIME_TYPES[ext] ?? "application/octet-stream";
  const range = req.headers.range;

  res.setHeader("Content-Type", mime);
  res.setHeader("Accept-Ranges", "bytes");
  res.setHeader("Cache-Control", "no-cache");

  if (range) {
    const match = /^bytes=(\d*)-(\d*)$/.exec(range);
    if (!match) {
      res.statusCode = 416;
      res.setHeader("Content-Range", `bytes */${stat.size}`);
      res.end();
      return;
    }
    const start = match[1] ? Number.parseInt(match[1], 10) : 0;
    const end = match[2]
      ? Math.min(Number.parseInt(match[2], 10), stat.size - 1)
      : stat.size - 1;
    if (
      Number.isNaN(start) ||
      Number.isNaN(end) ||
      start > end ||
      start >= stat.size
    ) {
      res.statusCode = 416;
      res.setHeader("Content-Range", `bytes */${stat.size}`);
      res.end();
      return;
    }
    res.statusCode = 206;
    res.setHeader("Content-Range", `bytes ${start}-${end}/${stat.size}`);
    res.setHeader("Content-Length", String(end - start + 1));
    fs.createReadStream(realTarget, { start, end }).pipe(res);
    return;
  }

  res.statusCode = 200;
  res.setHeader("Content-Length", String(stat.size));
  fs.createReadStream(realTarget).pipe(res);
}

function attachProjectMiddleware(
  middlewares: Connect.Server,
  projectDir: string,
): void {
  middlewares.use((req, res, next) => {
    const urlObj = new URL(req.url ?? "/", "http://127.0.0.1");
    if (urlObj.pathname === "/api/health") {
      res.setHeader("Content-Type", "application/json; charset=utf-8");
      res.setHeader("Cache-Control", "no-store");
      try {
        const payload = loadProjectPayload(projectDir);
        res.end(
          JSON.stringify({
            ok: true,
            title: payload.project.title ?? payload.projectDirName,
            updatedAt: payload.updatedAt,
          }),
        );
      } catch (err) {
        res.statusCode = 500;
        res.end(JSON.stringify({ ok: false, error: String(err) }));
      }
      return;
    }

    if (urlObj.pathname === "/api/project") {
      res.setHeader("Content-Type", "application/json; charset=utf-8");
      res.setHeader("Cache-Control", "no-store");
      try {
        const payload = loadProjectPayload(projectDir);
        res.end(JSON.stringify(payload));
      } catch (err) {
        res.statusCode = 500;
        res.end(JSON.stringify({ error: String(err) }));
      }
      return;
    }

    serveMediaRequest(projectDir, req, res, next);
  });
}

export function filmProjectPlugin(fallbackDir: string): Plugin {
  const projectDir = resolveProjectDir(process.env.MOVIE_PROJECT, fallbackDir);

  return {
    name: "movie-maker-film-project",
    configureServer(server: ViteDevServer) {
      attachProjectMiddleware(server.middlewares, projectDir);

      let timer: ReturnType<typeof setTimeout> | null = null;
      const notify = () => {
        if (timer) clearTimeout(timer);
        timer = setTimeout(() => {
          server.ws.send({
            type: "custom",
            event: "movie:project-updated",
            data: { ts: Date.now() },
          });
        }, 180);
      };

      const watchers: fs.FSWatcher[] = [];
      const watchTarget = (dir: string) => {
        if (!fs.existsSync(dir)) return;
        try {
          watchers.push(fs.watch(dir, { persistent: false }, notify));
        } catch {
          // Ignore directories that cannot be watched on the host filesystem.
        }
      };

      watchTarget(projectDir);
      for (const sub of [
        "01_assets",
        "02_clips",
        "04_audio",
        "05_output",
        "05_output/stems",
      ]) {
        watchTarget(path.join(projectDir, sub));
      }

      server.httpServer?.once("close", () => {
        if (timer) clearTimeout(timer);
        for (const w of watchers) w.close();
      });
    },
    configurePreviewServer(server) {
      attachProjectMiddleware(server.middlewares, projectDir);
    },
  };
}
