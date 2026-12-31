import { describe, expect, test } from "bun:test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { loadProjectPayload, resolveProjectDir } from "../server/filmPlugin";
import { PHASES } from "../src/model/phases";
import { ReviewStore } from "../src/model/reviewStore";
import type { FilmProject } from "../src/model/types";

describe("filmPlugin project loader", () => {
  test("resolves project directory from either folder or project.json path", () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "mm-studio-"));
    try {
      const manifest = path.join(tmp, "project.json");
      fs.writeFileSync(manifest, JSON.stringify({ id: "demo", title: "Demo" }));
      expect(resolveProjectDir(tmp, "/fallback")).toBe(path.resolve(tmp));
      expect(resolveProjectDir(manifest, "/fallback")).toBe(path.resolve(tmp));
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  });

  test("maps local media to /media URLs, links ref previews, and blocks path traversal", () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "mm-studio-media-"));
    try {
      fs.mkdirSync(path.join(tmp, "01_assets"), { recursive: true });
      fs.mkdirSync(path.join(tmp, "02_clips"), { recursive: true });
      fs.writeFileSync(path.join(tmp, "01_assets/CHAR_01.jpg"), "fake-jpg");
      fs.writeFileSync(path.join(tmp, "02_clips/SHOT_01.mp4"), "fake-mp4");

      const project = {
        id: "test-film",
        title: "测试片",
        logline: "测试故事线",
        assets: [
          { id: "CHAR_01", role: "主角定妆", file: "01_assets/CHAR_01.jpg" },
          { id: "ESCAPE", role: "非法越界", file: "../../etc/passwd" },
        ],
        shots: [
          {
            id: "SHOT_01",
            scene: "开场",
            duration: 6,
            refs: ["CHAR_01"],
            clip: "02_clips/SHOT_01.mp4",
          },
        ],
      };
      fs.writeFileSync(path.join(tmp, "project.json"), JSON.stringify(project));

      const payload = loadProjectPayload(tmp);
      expect(payload.availability.script).toBe(true);
      expect(payload.availability.lookdev).toBe(true);
      expect(payload.availability.dailies).toBe(true);
      expect(payload.availability.mixing).toBe(false);

      const assets = payload.project.assets as Array<Record<string, unknown>>;
      expect(String(assets[0].src)).toMatch(
        /^\/media\/01_assets\/CHAR_01\.jpg\?v=\d+$/,
      );
      expect(assets[1].src).toBe("");
      expect(assets[1].file_exists).toBe(false);

      const shots = payload.project.shots as Array<Record<string, unknown>>;
      expect(String(shots[0].clip_src)).toMatch(
        /^\/media\/02_clips\/SHOT_01\.mp4\?v=\d+$/,
      );
      const previews = shots[0].ref_previews as Array<{
        id: string;
        src: string;
      }>;
      expect(previews.length).toBe(1);
      expect(previews[0].id).toBe("CHAR_01");
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
  });
});

describe("cinema pipeline terminology & review export", () => {
  test("uses professional film production phase terminology without game-level wording", () => {
    const labels = PHASES.map((p) => p.shortLabel);
    expect(labels).toEqual([
      "剧作分镜",
      "视觉定调",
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
      id: "lvyinv",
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
    expect(md).toContain("审片修改单 · 《绿衣女》 · 03 每日样片审片室");
    expect(md).toContain("## 签核通过（1 项）");
    expect(md).toContain("SHOT_01");
    expect(md).toContain("**SHOT_02** [退回重拍 (RETAKE)]");
    expect(md).toContain("修改 `trim_end`：5.80");
    expect(md).toContain("其余镜头节奏满意。");
  });
});
