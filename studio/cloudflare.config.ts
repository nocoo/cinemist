import { bindings, defineConfig } from "cf/config";

export default defineConfig((ctx) => {
  const mode = ctx.mode ?? "production";
  const workerName = process.env.MOVIE_WORKER_NAME?.trim() || "movie-maker";
  const customDomain = process.env.MOVIE_WORKER_DOMAIN?.trim() || "";
  const mediaCdnBase = process.env.MOVIE_CDN_BASE?.trim() || "";
  const d1Name = process.env.MOVIE_D1_NAME?.trim() || "movie-maker";
  const d1Id = process.env.MOVIE_D1_ID?.trim() || "";
  const isProd = mode === "production";
  const isTest = mode === "test";

  return {
    worker: {
      name: workerName,
      compatibilityDate: "2026-12-31",
      entrypoint: "./worker/index.ts",
      ...(isProd && customDomain ? { domains: [customDomain] } : {}),
      workersDev: !isProd || !customDomain,
      assets: {
        notFoundHandling: "single-page-application",
        runWorkerFirst: ["/api/*"],
      },
      env: {
        ASSETS: bindings.assets(),
        DB: bindings.d1({
          name: d1Name,
          ...(isTest
            ? {
                id: d1Id || "00000000-0000-4000-8000-000000000001",
                dev: { remote: false },
              }
            : d1Id
              ? { id: d1Id }
              : {}),
        }),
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
