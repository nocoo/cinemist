import { describe, expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import {
  discoverIssueDirs,
  loadIssuePayload,
  loadLibraryCatalog,
  resolveLibraryRoot,
} from "../server/filmPlugin";
import { PHASES } from "../src/model/phases";
import { ReviewStore } from "../src/model/reviewStore";
import { getTrackedIds, type FilmProject } from "../src/model/types";
import { parseHashRoute } from "../src/viewmodel/screeningRoomVM";
import worker from "../worker/index";

test("live endpoint checks D1 and returns canonical JSON", async () => {
  const request = new Request("https://cinemist.hexly.ai/api/live");
  const env = (ok: number) =>
    ({
      DB: {
        prepare: (sql: string) => {
          expect(sql).toBe("SELECT 1 AS ok");
          return { first: async () => ({ ok }) };
        },
      },
    }) as unknown as Env;
  const good = await worker.fetch(request, env(1));
  expect(good.status).toBe(200);
  expect(good.headers.get("cache-control")).toBe("no-store");
  expect(good.headers.get("x-robots-tag")).toBe("noindex");
  expect(await good.json()).toEqual({
    status: "ok",
    version: "1.0.0",
    checks: { db: "ok" },
  });
  const bad = await worker.fetch(request, env(0));
  expect(bad.status).toBe(503);
  expect(await bad.json()).toEqual({
    status: "down",
    version: "1.0.0",
    checks: { db: "error" },
  });
});

describe("multi-issue film library loader", () => {
  test("discovers independent issue folders, isolates media URLs, and blocks traversal", () => {
    const lib = fs.mkdtempSync(path.join(os.tmpdir(), "mm-lib-"));
    try {
      const ep1 = path.join(lib, "001-alpha");
      const ep2 = path.join(lib, "002-beta");
      fs.mkdirSync(path.join(ep1, "keyframes"), { recursive: true });
      fs.mkdirSync(path.join(ep1, "assets"), { recursive: true });
      fs.mkdirSync(path.join(ep1, "clips"), { recursive: true });
      fs.mkdirSync(path.join(ep1, "output"), { recursive: true });
      fs.mkdirSync(path.join(ep2, "output"), { recursive: true });

      fs.writeFileSync(path.join(ep1, "keyframes/KF_SHOT_01.png"), "fake-kf");
      fs.writeFileSync(path.join(ep1, "assets/CHAR_01.jpg"), "fake-jpg");
      fs.writeFileSync(path.join(ep1, "clips/SHOT_01.mp4"), "fake-mp4");
      fs.writeFileSync(path.join(ep1, "output/cover_3x4.jpg"), "fake-poster-1");
      fs.writeFileSync(path.join(ep2, "output/cover_3x4.jpg"), "fake-poster-2");

      fs.writeFileSync(
        path.join(ep1, "project.json"),
        JSON.stringify({
          schema_version: "1.0",
          id: "001-alpha",
          title: "第一期样片",
          issue: { number: "01", date: "2026-12-30", status: "dailies" },
          logline: "测试第一期",
          poster: "output/cover_3x4.jpg",
          assets: [
            { id: "CHAR_01", role: "主角", file: "assets/CHAR_01.jpg" },
            {
              id: "LEAK",
              role: "跨期越界",
              file: "../002-beta/output/cover_3x4.jpg",
            },
          ],
          shots: [
            {
              id: "SHOT_01",
              scene: "开场",
              duration: 6,
              keyframe: "keyframes/KF_SHOT_01.png",
              refs: ["CHAR_01"],
              clip: "clips/SHOT_01.mp4",
            },
          ],
        }),
      );

      fs.writeFileSync(
        path.join(ep2, "project.json"),
        JSON.stringify({
          schema_version: "1.0",
          id: "002-beta",
          title: "第二期样片",
          issue: { number: "02", date: "2026-12-31", status: "mastered" },
          logline: "测试第二期",
          poster: "output/cover_3x4.jpg",
          assets: [],
          shots: [{ id: "SHOT_01", scene: "序幕", duration: 5 }],
        }),
      );

      expect(resolveLibraryRoot(lib, "/fallback")).toBe(path.resolve(lib));
      expect(discoverIssueDirs(lib).length).toBe(2);

      const { catalog } = loadLibraryCatalog(lib);
      expect(catalog.issues.length).toBe(2);
      // Sorted newest issue first
      expect(catalog.issues[0].id).toBe("002-beta");
      expect(catalog.issues[1].id).toBe("001-alpha");
      expect(catalog.issues[0].posterUrl).toMatch(
        /^\/media\/002-beta\/output\/cover_3x4\.jpg\?v=\d+$/,
      );

      expect(catalog.issues[1].counts.keyframesReady).toBe(1);
      const { detail } = loadIssuePayload(ep1);
      const assets = detail.project.assets as Array<Record<string, unknown>>;
      expect(String(assets[0].src)).toMatch(
        /^\/media\/001-alpha\/assets\/CHAR_01\.jpg\?v=\d+$/,
      );
      expect(assets[1].src).toBe("");
      expect(assets[1].file_exists).toBe(false);

      const shots = detail.project.shots as Array<Record<string, unknown>>;
      expect(String(shots[0].clip_src)).toMatch(
        /^\/media\/001-alpha\/clips\/SHOT_01\.mp4\?v=\d+$/,
      );
      const previews = shots[0].ref_previews as Array<{
        id: string;
        src: string;
      }>;
      expect(previews.length).toBe(1);
      expect(previews[0].id).toBe("CHAR_01");
    } finally {
      fs.rmSync(lib, { recursive: true, force: true });
    }
  });
});

describe("routing, cinema terminology & review export", () => {
  test("parses lobby and per-issue screening room hash routes", () => {
    expect(parseHashRoute("")).toEqual({
      route: "lobby",
      issueId: null,
      phase: "script",
    });
    expect(parseHashRoute("#/")).toEqual({
      route: "lobby",
      issueId: null,
      phase: "script",
    });
    expect(parseHashRoute("#/film/001-lvyinv/dailies")).toEqual({
      route: "film",
      issueId: "001-lvyinv",
      phase: "dailies",
    });
    expect(parseHashRoute("#/film/001-lvyinv/invalid")).toEqual({
      route: "film",
      issueId: "001-lvyinv",
      phase: "script",
    });
  });

  test("uses professional film production phase terminology without game-level wording", () => {
    const labels = PHASES.map((p) => p.shortLabel);
    expect(labels).toEqual([
      "剧作分镜",
      "视觉定调",
      "角色音色",
      "每日样片",
      "精剪混录",
      "母版交付",
    ]);
    const allText = JSON.stringify(PHASES);
    expect(allText).not.toContain("第一关");
    expect(allText).not.toContain("第二关");
    expect(allText).not.toContain("关卡");
  });

  test("formats phase revision sheet in Markdown", () => {
    const project: FilmProject = {
      id: "001-lvyinv",
      title: "绿衣女",
      shots: [
        { id: "SHOT_01", scene: "古寺孤灯" },
        { id: "SHOT_02", scene: "书生夜读" },
      ],
    };
    const store = new ReviewStore(project);
    const md = store.formatPhaseMarkdown("dailies", project, {
      items: {
        SHOT_01: { decision: "print", note: "" },
        SHOT_02: { decision: "retake", note: "烛光色调偏冷，请重拍暖黄烛光" },
      },
      edits: { SHOT_02: { trim_end: "5.80" } },
      directorNote: "其余镜头节奏满意。",
    });
    expect(md).toContain("审片修改单 · 《绿衣女》 · 04 每日样片审片室");
    expect(md).toContain("## 签核通过（1 项）");
    expect(md).toContain("SHOT_01");
    expect(md).toContain("**SHOT_02** [退回重拍 (RETAKE)]");
    expect(md).toContain("修改 `trim_end`：5.80");
    expect(md).toContain("其余镜头节奏满意。");
  });

  test("assigns theatrical 3:4 poster review strictly to 06 mastering, not 05 mixing", () => {
    const project: FilmProject = {
      id: "002-liansuo",
      title: "连琐",
      cut: {
        video_src: "/v.mp4",
        cover_src: "/cover.jpg",
        qa_sheet_src: "/qa.jpg",
        stems: [{ id: "mix", src: "/mix.wav" }],
      },
      delivery: {
        video_src: "/v.mp4",
        cover_src: "/cover.jpg",
        qa_sheet_src: "/qa.jpg",
      },
    };
    expect(getTrackedIds("mixing", project)).toEqual([
      "MASTER_VIDEO",
      "AUDIO_STEMS",
      "QA_SHEET",
    ]);
    expect(getTrackedIds("mastering", project)).toEqual([
      "MASTER_VIDEO",
      "COVER_3X4",
      "QA_SHEET",
    ]);
  });
});
