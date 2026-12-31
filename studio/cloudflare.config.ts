import { bindings, defineConfig } from "cf/config";

export default defineConfig((ctx) => {
  const mode = ctx.mode ?? "production";
  const workerName = process.env.MOVIE_WORKER_NAME?.trim() || "movie-maker";
  const customDomain = process.env.MOVIE_WORKER_DOMAIN?.trim() || "";
  const mediaCdnBase = process.env.MOVIE_CDN_BASE?.trim() || "";
  const isProd = mode === "production";

  return {
    worker: {
      name: workerName,
      compatibilityDate: "2026-12-31",
      entrypoint: "./worker/index.ts",
      ...(isProd && customDomain ? { domains: [customDomain] } : {}),
      workersDev: !isProd || !customDomain,
      assets: {
        notFoundHandling: "single-page-application",
        runWorkerFirst: ["/api/health"],
      },
      env: {
        ASSETS: bindings.assets(),
        STUDIO_MODE: bindings.text(mode),
        MEDIA_CDN_BASE: bindings.text(mediaCdnBase),
      },
      observability: {
        enabled: true,
        logs: { enabled: true, persist: true },
        traces: { enabled: true, persist: true },
      },
    },
  };
});
