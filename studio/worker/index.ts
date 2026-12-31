export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    if (url.pathname === "/api/health") {
      return Response.json(
        {
          ok: true,
          service: "movie-maker-studio",
          mode: env.STUDIO_MODE,
          cdn: env.MEDIA_CDN_BASE || null,
        },
        {
          headers: { "Cache-Control": "no-store" },
        },
      );
    }

    return env.ASSETS.fetch(request);
  },
} satisfies ExportedHandler<Env>;
