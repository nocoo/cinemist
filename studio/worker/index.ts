interface CatalogRow {
  library_name: string;
  summary_json: string;
  updated_at: number;
}

interface DetailRow {
  detail_json: string;
}

interface HealthRow {
  issue_count: number;
  latest_updated: number | null;
}

const JSON_HEADERS = {
  "Content-Type": "application/json; charset=utf-8",
  "Cache-Control": "no-store",
};

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    if (url.pathname.startsWith("/api/")) {
      if (request.method !== "GET" && request.method !== "HEAD") {
        return Response.json(
          { error: "Method not allowed" },
          { status: 405, headers: JSON_HEADERS },
        );
      }

      if (url.pathname === "/api/health") {
        try {
          const row = await env.DB.prepare(
            "SELECT COUNT(*) AS issue_count, MAX(updated_at) AS latest_updated FROM issues",
          ).first<HealthRow>();
          return Response.json(
            {
              ok: true,
              service: "movie-maker-studio",
              mode: env.STUDIO_MODE,
              storage: "d1+r2",
              cdn: env.MEDIA_CDN_BASE || null,
              issueCount: Number(row?.issue_count ?? 0),
              updatedAt: Number(row?.latest_updated ?? 0),
            },
            { headers: JSON_HEADERS },
          );
        } catch (err) {
          return Response.json(
            {
              ok: false,
              error: err instanceof Error ? err.message : String(err),
            },
            { status: 500, headers: JSON_HEADERS },
          );
        }
      }

      if (
        url.pathname === "/api/catalog" ||
        url.pathname === "/api/catalog.json"
      ) {
        try {
          const { results } = await env.DB.prepare(
            `SELECT library_name, summary_json, updated_at
             FROM issues
             ORDER BY sort_num IS NULL ASC, sort_num DESC, date DESC, id ASC`,
          ).all<CatalogRow>();

          const rows = results ?? [];
          let latestUpdated = 0;
          const issues: unknown[] = [];
          for (const row of rows) {
            if (row.updated_at > latestUpdated) latestUpdated = row.updated_at;
            issues.push(JSON.parse(row.summary_json));
          }
          const libraryName = rows[0]?.library_name || "films";
          return Response.json(
            {
              libraryName,
              updatedAt: latestUpdated,
              issues,
            },
            { headers: JSON_HEADERS },
          );
        } catch (err) {
          return Response.json(
            { error: err instanceof Error ? err.message : String(err) },
            { status: 500, headers: JSON_HEADERS },
          );
        }
      }

      if (url.pathname.startsWith("/api/issues/")) {
        const rawSegment = url.pathname.slice("/api/issues/".length);
        const stripped = rawSegment.endsWith(".json")
          ? rawSegment.slice(0, -".json".length)
          : rawSegment;
        let issueId: string;
        try {
          issueId = decodeURIComponent(stripped);
        } catch {
          return Response.json(
            { error: "Invalid issue id" },
            { status: 400, headers: JSON_HEADERS },
          );
        }

        try {
          const row = await env.DB.prepare(
            "SELECT detail_json FROM issues WHERE id = ?",
          )
            .bind(issueId)
            .first<DetailRow>();

          if (!row) {
            return Response.json(
              { error: `Issue not found: ${issueId}` },
              { status: 404, headers: JSON_HEADERS },
            );
          }

          return new Response(row.detail_json, {
            status: 200,
            headers: JSON_HEADERS,
          });
        } catch (err) {
          return Response.json(
            { error: err instanceof Error ? err.message : String(err) },
            { status: 500, headers: JSON_HEADERS },
          );
        }
      }

      return Response.json(
        { error: "Not found" },
        { status: 404, headers: JSON_HEADERS },
      );
    }

    return env.ASSETS.fetch(request);
  },
} satisfies ExportedHandler<Env>;
