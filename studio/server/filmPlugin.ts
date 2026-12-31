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
  "script" | "lookdev" | "casting" | "dailies" | "mixing" | "mastering";

export interface IssueMetaRaw {
  number?: string;
  date?: string;
  status?: string;
  tags?: string[];
}

export interface RawProject {
  schema_version?: string;
  id?: string;
  title?: string;
  english_title?: string;
  issue?: IssueMetaRaw;
  mode?: string;
  logline?: string;
  intent?: string;
  duration_target?: string;
  aspect?: string;
  fps?: number;
  dialogue_mode?: string;
  continuity?: string;
  sound_design?: string;
  poster?: string;
  modules?: Record<string, boolean>;
  models?: Record<string, string>;
  palette?: Array<{ name: string; hex: string }>;
  cast?: Array<Record<string, unknown>>;
  assets?: Array<Record<string, unknown>>;
  shots?: Array<Record<string, unknown>>;
  cut?: Record<string, unknown>;
  delivery?: Record<string, unknown>;
}

export interface CatalogIssueSummary {
  id: string;
  dirName: string;
  issueNumber: string;
  date: string;
  status: string;
  tags: string[];
  title: string;
  englishTitle: string;
  logline: string;
  durationTarget: string;
  aspect: string;
  fps: number;
  dialogueMode: string;
  posterUrl: string;
  models: Record<string, string>;
  palette: Array<{ name: string; hex: string }>;
  specs: Record<string, string>;
  ledger: Record<string, string>;
  counts: {
    shots: number;
    keyframesReady: number;
    clipsReady: number;
    assets: number;
    assetsReady: number;
    cast: number;
    voicesReady: number;
    stemsReady: number;
  };
  availability: Record<PhaseKey, boolean>;
  updatedAt: number;
}

export interface CatalogApiResponse {
  libraryName: string;
  updatedAt: number;
  issues: CatalogIssueSummary[];
}

export interface IssueApiResponse {
  issueId: string;
  projectDirName: string;
  updatedAt: number;
  availability: Record<PhaseKey, boolean>;
  project: Record<string, unknown>;
}

export function resolveLibraryRoot(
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

export function discoverIssueDirs(rootDir: string): string[] {
  const abs = path.resolve(rootDir);
  if (!fs.existsSync(abs) || !fs.statSync(abs).isDirectory()) {
    return [];
  }
  if (fs.existsSync(path.join(abs, "project.json"))) {
    return [abs];
  }
  const entries = fs.readdirSync(abs, { withFileTypes: true });
  return entries
    .filter((entry) => entry.isDirectory() && !entry.name.startsWith("."))
    .map((entry) => path.join(abs, entry.name))
    .filter((dir) => fs.existsSync(path.join(dir, "project.json")))
    .sort();
}

function toIsolatedMediaUrl(
  issueId: string,
  rawPath: unknown,
  issueDir: string,
): { url: string; exists: boolean } {
  if (typeof rawPath !== "string" || !rawPath.trim()) {
    return { url: "", exists: false };
  }
  const trimmed = rawPath.trim();
  if (
    path.isAbsolute(trimmed) ||
    trimmed.startsWith("~") ||
    trimmed.includes("\\")
  ) {
    return { url: "", exists: false };
  }
  const realRoot = fs.realpathSync(issueDir);
  const candidate = path.resolve(realRoot, trimmed);
  if (!fs.existsSync(candidate) || !fs.statSync(candidate).isFile()) {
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
  return {
    url: `/media/${encodeURIComponent(issueId)}/${rel}?v=${Math.trunc(stat.mtimeMs)}`,
    exists: true,
  };
}

function readRawProject(issueDir: string): { raw: RawProject; mtime: number } {
  const manifestPath = path.join(issueDir, "project.json");
  const stat = fs.statSync(manifestPath);
  const raw = JSON.parse(fs.readFileSync(manifestPath, "utf-8")) as RawProject;
  return { raw, mtime: Math.trunc(stat.mtimeMs) };
}

export function loadIssuePayload(issueDir: string): {
  summary: CatalogIssueSummary;
  detail: IssueApiResponse;
} {
  const { raw, mtime } = readRawProject(issueDir);
  const dirName = path.basename(issueDir);
  const issueId = (typeof raw.id === "string" && raw.id.trim()) || dirName;
  const data = structuredClone(raw) as Record<string, unknown>;
  data.id = issueId;

  const assets = Array.isArray(data.assets)
    ? (data.assets as Array<Record<string, unknown>>)
    : [];
  const assetUrlMap = new Map<string, string>();
  let assetsReady = 0;

  for (const asset of assets) {
    const resolved = toIsolatedMediaUrl(issueId, asset.file, issueDir);
    asset.src = resolved.url;
    asset.file_exists = resolved.exists;
    if (resolved.exists) assetsReady += 1;
    if (typeof asset.id === "string" && resolved.url) {
      assetUrlMap.set(asset.id, resolved.url);
    }
  }

  const cast = Array.isArray(data.cast)
    ? (data.cast as Array<Record<string, unknown>>)
    : [];
  let voicesReady = 0;
  for (const member of cast) {
    const audioRes = toIsolatedMediaUrl(issueId, member.sample_audio, issueDir);
    member.sample_audio_src = audioRes.url;
    member.audio_exists = audioRes.exists;
    if (audioRes.exists) voicesReady += 1;
    const avId =
      typeof member.avatar_asset === "string" ? member.avatar_asset : "";
    member.avatar_src = avId ? (assetUrlMap.get(avId) ?? "") : "";
  }

  const shots = Array.isArray(data.shots)
    ? (data.shots as Array<Record<string, unknown>>)
    : [];
  let clipsReady = 0;
  let keyframesReady = 0;

  for (const shot of shots) {
    const clipRes = toIsolatedMediaUrl(issueId, shot.clip, issueDir);
    const hdRes = toIsolatedMediaUrl(issueId, shot.hd_clip, issueDir);
    const kfRes = toIsolatedMediaUrl(issueId, shot.keyframe, issueDir);
    shot.clip_src = clipRes.url;
    shot.hd_src = hdRes.url;
    shot.keyframe_src = kfRes.url;
    if (clipRes.exists || hdRes.exists) clipsReady += 1;
    if (kfRes.exists) keyframesReady += 1;

    const refs = Array.isArray(shot.refs) ? (shot.refs as string[]) : [];
    shot.ref_previews = refs
      .map((id) => ({ id, src: assetUrlMap.get(id) ?? "" }))
      .filter((entry) => Boolean(entry.src));
  }

  const cut = (
    data.cut && typeof data.cut === "object" ? data.cut : {}
  ) as Record<string, unknown>;
  const cutVideo = toIsolatedMediaUrl(issueId, cut.video, issueDir);
  const cutCover = toIsolatedMediaUrl(
    issueId,
    cut.cover ?? raw.poster,
    issueDir,
  );
  const cutQa = toIsolatedMediaUrl(issueId, cut.qa_sheet, issueDir);
  cut.video_src = cutVideo.url;
  cut.cover_src = cutCover.url;
  cut.qa_sheet_src = cutQa.url;

  const stems = Array.isArray(cut.stems)
    ? (cut.stems as Array<Record<string, unknown>>)
    : [];
  let stemsReady = 0;
  for (const stem of stems) {
    const res = toIsolatedMediaUrl(issueId, stem.file, issueDir);
    stem.src = res.url;
    stem.file_exists = res.exists;
    if (res.exists) stemsReady += 1;
  }
  data.cut = cut;

  const delivery = (
    data.delivery && typeof data.delivery === "object" ? data.delivery : {}
  ) as Record<string, unknown>;
  const delVideo = toIsolatedMediaUrl(
    issueId,
    delivery.video ?? cut.video,
    issueDir,
  );
  const delCover = toIsolatedMediaUrl(
    issueId,
    delivery.cover ?? raw.poster ?? cut.cover,
    issueDir,
  );
  const delQa = toIsolatedMediaUrl(
    issueId,
    delivery.qa_sheet ?? cut.qa_sheet,
    issueDir,
  );
  delivery.video_src = delVideo.url;
  delivery.cover_src = delCover.url;
  delivery.qa_sheet_src = delQa.url;
  data.delivery = delivery;

  const posterRes = toIsolatedMediaUrl(
    issueId,
    raw.poster ?? delivery.cover ?? cut.cover,
    issueDir,
  );
  data.poster_src = posterRes.url;

  const availability: Record<PhaseKey, boolean> = {
    script: shots.length > 0 || Boolean(data.logline || data.intent),
    lookdev: assets.length > 0 || assetsReady > 0,
    casting: cast.length > 0 || voicesReady > 0,
    dailies: clipsReady > 0 || shots.some((s) => Boolean(s.clip || s.hd_clip)),
    mixing: cutVideo.exists || stemsReady > 0 || cutQa.exists,
    mastering:
      delVideo.exists ||
      delCover.exists ||
      Boolean(delivery.ledger) ||
      cutVideo.exists,
  };

  const issueMeta = raw.issue ?? {};
  const specs = ((delivery.specs && typeof delivery.specs === "object"
    ? delivery.specs
    : cut.specs) ?? {}) as Record<string, string>;
  const ledger = (
    delivery.ledger && typeof delivery.ledger === "object"
      ? delivery.ledger
      : {}
  ) as Record<string, string>;

  const summary: CatalogIssueSummary = {
    id: issueId,
    dirName,
    issueNumber: issueMeta.number ?? "01",
    date: issueMeta.date ?? "",
    status: issueMeta.status ?? (delVideo.exists ? "mastered" : "preprod"),
    tags: Array.isArray(issueMeta.tags) ? issueMeta.tags : [],
    title: raw.title ?? dirName,
    englishTitle: raw.english_title ?? "",
    logline: raw.logline ?? raw.intent ?? "",
    durationTarget: raw.duration_target ?? "—",
    aspect: raw.aspect ?? "16:9",
    fps: typeof raw.fps === "number" ? raw.fps : 24,
    dialogueMode: raw.dialogue_mode ?? "",
    posterUrl: posterRes.url,
    models: raw.models ?? {},
    palette: Array.isArray(raw.palette) ? raw.palette : [],
    specs,
    ledger,
    counts: {
      shots: shots.length,
      keyframesReady,
      clipsReady,
      assets: assets.length,
      assetsReady,
      cast: cast.length,
      voicesReady,
      stemsReady,
    },
    availability,
    updatedAt: mtime,
  };

  const detail: IssueApiResponse = {
    issueId,
    projectDirName: dirName,
    updatedAt: mtime,
    availability,
    project: data,
  };

  return { summary, detail };
}

export function loadLibraryCatalog(libraryRoot: string): {
  catalog: CatalogApiResponse;
  issueDirs: Map<string, string>;
} {
  const dirs = discoverIssueDirs(libraryRoot);
  const issues: CatalogIssueSummary[] = [];
  const issueDirs = new Map<string, string>();
  let latestMtime = 0;

  for (const dir of dirs) {
    try {
      const { summary } = loadIssuePayload(dir);
      issues.push(summary);
      issueDirs.set(summary.id, dir);
      if (summary.updatedAt > latestMtime) latestMtime = summary.updatedAt;
    } catch {
      // Skip malformed issue folder rather than taking down the entire lobby.
    }
  }

  issues.sort((a, b) => {
    const na = Number.parseInt(a.issueNumber, 10);
    const nb = Number.parseInt(b.issueNumber, 10);
    if (!Number.isNaN(na) && !Number.isNaN(nb) && na !== nb) return nb - na;
    return b.date.localeCompare(a.date) || a.id.localeCompare(b.id);
  });

  return {
    catalog: {
      libraryName: path.basename(path.resolve(libraryRoot)),
      updatedAt: latestMtime,
      issues,
    },
    issueDirs,
  };
}

function serveMediaRequest(
  libraryRoot: string,
  req: IncomingMessage,
  res: ServerResponse,
  next: Connect.NextFunction,
): void {
  const urlObj = new URL(req.url ?? "/", "http://127.0.0.1");
  if (!urlObj.pathname.startsWith("/media/")) {
    next();
    return;
  }

  const rest = urlObj.pathname.slice("/media/".length);
  const slashIdx = rest.indexOf("/");
  if (slashIdx <= 0) {
    res.statusCode = 400;
    res.end("Missing issue scope in media path");
    return;
  }

  let issueId: string;
  let decodedRel: string;
  try {
    issueId = decodeURIComponent(rest.slice(0, slashIdx));
    decodedRel = decodeURIComponent(rest.slice(slashIdx + 1));
  } catch {
    res.statusCode = 400;
    res.end("Invalid media path");
    return;
  }

  const { issueDirs } = loadLibraryCatalog(libraryRoot);
  const issueDir = issueDirs.get(issueId);
  if (!issueDir) {
    res.statusCode = 404;
    res.end("Unknown issue");
    return;
  }

  const realRoot = fs.realpathSync(issueDir);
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

function attachLibraryMiddleware(
  middlewares: Connect.Server,
  libraryRoot: string,
): void {
  middlewares.use((req, res, next) => {
    const urlObj = new URL(req.url ?? "/", "http://127.0.0.1");

    if (urlObj.pathname === "/api/health") {
      res.setHeader("Content-Type", "application/json; charset=utf-8");
      res.setHeader("Cache-Control", "no-store");
      try {
        const { catalog } = loadLibraryCatalog(libraryRoot);
        res.end(
          JSON.stringify({
            ok: true,
            libraryName: catalog.libraryName,
            issueCount: catalog.issues.length,
            updatedAt: catalog.updatedAt,
          }),
        );
      } catch (err) {
        res.statusCode = 500;
        res.end(JSON.stringify({ ok: false, error: String(err) }));
      }
      return;
    }

    if (
      urlObj.pathname === "/api/catalog" ||
      urlObj.pathname === "/api/catalog.json"
    ) {
      res.setHeader("Content-Type", "application/json; charset=utf-8");
      res.setHeader("Cache-Control", "no-store");
      try {
        const { catalog } = loadLibraryCatalog(libraryRoot);
        res.end(JSON.stringify(catalog));
      } catch (err) {
        res.statusCode = 500;
        res.end(JSON.stringify({ error: String(err) }));
      }
      return;
    }

    if (urlObj.pathname.startsWith("/api/issues/")) {
      res.setHeader("Content-Type", "application/json; charset=utf-8");
      res.setHeader("Cache-Control", "no-store");
      const rawSegment = urlObj.pathname.slice("/api/issues/".length);
      const rawId = rawSegment.endsWith(".json")
        ? rawSegment.slice(0, -".json".length)
        : rawSegment;
      let issueId: string;
      try {
        issueId = decodeURIComponent(rawId);
      } catch {
        res.statusCode = 400;
        res.end(JSON.stringify({ error: "Invalid issue id" }));
        return;
      }
      try {
        const { issueDirs } = loadLibraryCatalog(libraryRoot);
        const dir = issueDirs.get(issueId);
        if (!dir) {
          res.statusCode = 404;
          res.end(JSON.stringify({ error: `Issue not found: ${issueId}` }));
          return;
        }
        const { detail } = loadIssuePayload(dir);
        res.end(JSON.stringify(detail));
      } catch (err) {
        res.statusCode = 500;
        res.end(JSON.stringify({ error: String(err) }));
      }
      return;
    }

    serveMediaRequest(libraryRoot, req, res, next);
  });
}

export function filmProjectPlugin(fallbackDir: string): Plugin {
  const libraryRoot = resolveLibraryRoot(
    process.env.MOVIE_LIBRARY ?? process.env.MOVIE_PROJECT,
    fallbackDir,
  );

  return {
    name: "movie-maker-film-library",
    configureServer(server: ViteDevServer) {
      attachLibraryMiddleware(server.middlewares, libraryRoot);

      let timer: ReturnType<typeof setTimeout> | null = null;
      const notify = () => {
        if (timer) clearTimeout(timer);
        timer = setTimeout(() => {
          server.ws.send({
            type: "custom",
            event: "movie:library-updated",
            data: { ts: Date.now() },
          });
        }, 200);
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

      watchTarget(libraryRoot);
      for (const issueDir of discoverIssueDirs(libraryRoot)) {
        watchTarget(issueDir);
        for (const sub of [
          "keyframes",
          "assets",
          "voices",
          "clips",
          "audio",
          "output",
          "output/stems",
        ]) {
          watchTarget(path.join(issueDir, sub));
        }
      }

      server.httpServer?.once("close", () => {
        if (timer) clearTimeout(timer);
        for (const w of watchers) w.close();
      });
    },
    configurePreviewServer(server) {
      attachLibraryMiddleware(server.middlewares, libraryRoot);
    },
  };
}
