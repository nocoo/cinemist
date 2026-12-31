import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from array import array
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import extract_last_frame
import init_issue
import movie
import package
import publish_cf
import review
import validate_issue


def brief():
    return {
        "intent": "Explain",
        "audience": "Travelers",
        "continuity": "Morning light",
        "flow": {"project": "demo", "profile": "fixture", "max_credits": 20},
        "shots": [
            {"id": "open", "seconds": 1, "image": {"prompt": "Station"}},
            {
                "id": "ride",
                "seconds": 4,
                "image": {
                    "provider": "nano",
                    "model": "gemini-nano-banana-3",
                    "refs": ["ref.jpg"],
                    "prompt": "Platform",
                },
                "video": {
                    "prompt": "Train arrives",
                    "model": "omni-1.2-flash",
                    "resolution": "720p",
                },
                "speech": {
                    "text": "Bienvenue",
                    "at": 0.2,
                    "voice": "Puck",
                    "style": "warm",
                    "model": "speech-v2",
                },
            },
            {"id": "exit", "seconds": 4, "video": {"prompt": "Train exits"}},
        ],
        "music": {"prompt": "Instrumental jazz", "model": "music-v2"},
    }


class MovieTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.manifest = self.root / "film.json"
        self.spec = brief()
        (self.root / "ref.jpg").write_bytes(b"fixture")
        (self.root / "ref2.jpg").write_bytes(b"fixture2")
        self.build = self.root / "film.build"
        self.empty_skills = self.root / "no_skills"
        self.empty_skills.mkdir()

    def invoke(self, mode="plan", *args):
        self.manifest.write_text(json.dumps(self.spec))
        out = io.StringIO()
        with (
            patch.object(
                sys,
                "argv",
                [
                    "movie",
                    mode,
                    str(self.manifest),
                    "--skills",
                    str(self.empty_skills),
                    *args,
                ],
            ),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            movie.main()
        return json.loads(out.getvalue())

    def test_offline(self):
        with patch("subprocess.run", side_effect=AssertionError):
            plan = self.invoke()
        self.assertFalse(self.build.exists())
        self.assertEqual(plan["mode"], "auto")
        self.assertEqual(plan["flow_cap_total"], 40)
        self.assertEqual(
            [j["provider"] for j in plan["jobs"]],
            ["gpt", "nano", "flow", "speech", "flow", "music"],
        )
        self.assertAlmostEqual(plan["tracks"][0]["start"], 1.2)
        self.assertEqual(plan["jobs"][2]["inputs"], ["ride-image"])
        self.assertEqual(plan["jobs"][2]["options"]["video_mode"], "i2v")
        self.assertEqual(plan["jobs"][4]["options"]["video_mode"], "t2v")

    def test_r2v_two_frame_chain_and_flow_image(self):
        self.spec["mode"] = "semi-auto"
        self.spec["flow"]["agent_composer"] = True
        self.spec["shots"] = [
            {
                "id": "s1",
                "seconds": 6,
                "image": {"provider": "flow", "model": "nano3", "prompt": "Temple"},
                "video": {
                    "model": "omni-1.2-flash",
                    "resolution": "720p",
                    "prompt": "Slow dolly in",
                },
            },
            {
                "id": "s2",
                "seconds": 6,
                "video": {
                    "model": "omni-1.2-flash",
                    "resolution": "720p",
                    "refs": ["ref.jpg", "ref2.jpg"],
                    "prompt": "Scholar in study",
                },
            },
            {
                "id": "s3",
                "seconds": 6,
                "video": {
                    "model": "omni-1.2-flash",
                    "resolution": "720p",
                    "chain_from": "s2",
                    "refs": ["ref.jpg"],
                    "prompt": "Tilt up to spider web",
                },
            },
            {
                "id": "s4",
                "seconds": 6,
                "image": {"file": "ref.jpg"},
                "video": {
                    "model": "omni-1.2-flash",
                    "resolution": "720p",
                    "end_frame": "ref2.jpg",
                    "prompt": "Finish ink stroke and fly",
                },
            },
        ]
        self.spec.pop("music")
        with patch("subprocess.run", side_effect=AssertionError):
            plan = self.invoke()
        self.assertEqual(plan["mode"], "semi-auto")
        jobs = {j["id"]: j for j in plan["jobs"]}
        self.assertEqual(jobs["s1-image"]["provider"], "flow-image")
        self.assertEqual(jobs["s2-video"]["options"]["video_mode"], "r2v")
        self.assertEqual(len(jobs["s2-video"]["inputs"]), 2)
        self.assertEqual(jobs["s3-video"]["options"]["video_mode"], "r2v")
        self.assertEqual(jobs["s3-video"]["options"]["chain_from"], "s2")
        self.assertEqual(jobs["s3-video"]["inputs"][0], "s2-video")
        self.assertEqual(jobs["s4-video"]["options"]["video_mode"], "i2v")
        self.assertTrue(jobs["s4-video"]["options"]["has_end_frame"])
        self.assertEqual(len(jobs["s4-video"]["inputs"]), 2)
        self.assertTrue(jobs["s4-video"]["options"]["agent_composer"])

        r2v_cmd = movie.command(jobs["s2-video"], ["/a.jpg", "/b.jpg"], Path("/out.mp4"), self.empty_skills)
        self.assertEqual(r2v_cmd[:2], ["video", "r2v"])
        self.assertEqual(r2v_cmd.count("--ref"), 2)

        two_cmd = movie.command(jobs["s4-video"], ["/start.jpg", "/end.jpg"], Path("/out.mp4"), self.empty_skills)
        self.assertEqual(two_cmd[:2], ["video", "i2v"])
        self.assertIn("--initial-frame", two_cmd)
        self.assertIn("--end-frame", two_cmd)

    def test_invalid_r2v_and_two_frame_constraints(self):
        self.spec["shots"] = [
            {
                "id": "bad_end",
                "seconds": 12,
                "image": {"file": "ref.jpg"},
                "video": {"model": "omni-1.2-flash", "end_frame": "ref2.jpg", "prompt": "Too long"},
            }
        ]
        with self.assertRaisesRegex(ValueError, "at most 10 seconds"):
            self.invoke()

        self.spec["shots"] = [
            {
                "id": "bad_chain",
                "seconds": 5,
                "video": {"model": "omni-1.2-flash", "chain_from": "missing", "prompt": "Bad"},
            }
        ]
        with self.assertRaisesRegex(ValueError, "Unknown earlier shot"):
            self.invoke()

    def test_cut_lengths_and_cross_cut_cast(self):
        shot = self.spec["shots"][1]
        shot["video"]["duration"] = shot.pop("seconds")
        shot.update(frames=21, in_frame=24, scene="Station", beat="See the number change")
        self.spec["cast"] = {"guide": {"voice": "Sulafat", "style": "Close and calm."}}
        self.spec["cues"] = [
            {
                "id": "change",
                "bus": "narration",
                "at": 0.8,
                "end": 3.2,
                "speaker": "guide",
                "text": "Platform sixteen.",
                "style": "Stress teen.",
            }
        ]
        with patch("subprocess.run", side_effect=AssertionError):
            plan = self.invoke()
        self.assertEqual(plan["frames"], 141)
        self.assertEqual([s["start_frame"] for s in plan["timeline"]], [0, 24, 45])
        jobs = {job["id"]: job for job in plan["jobs"]}
        self.assertEqual(jobs["ride-video"]["options"]["duration"], 4)
        self.assertEqual(
            jobs["change-cue"]["options"],
            {"voice": "Sulafat", "style": "Close and calm. Stress teen."},
        )

    def test_invalid(self):
        for change in [
            {"id": "../bad"},
            {"seconds": -1},
            {"frames": 24},
            {"in_frame": 1},
            {"overlay": "ref.jpg"},
            {"image": {"file": "../ref.jpg"}},
            {"clip": "ref.jpg"},
            {"image": {"provider": "other", "prompt": "x"}},
            {"id": "exit"},
            {"speech": {"text": "x", "at": 1}},
        ]:
            self.spec = brief()
            self.spec["shots"][0].update(change)
            with self.assertRaises(ValueError):
                self.invoke()

    def fixtures(self):
        for tool in ("ffmpeg", "ffprobe"):
            if (
                not shutil.which(tool)
                or subprocess.run([tool, "-version"], capture_output=True, check=False).returncode
            ):
                self.skipTest("Working FFmpeg and ffprobe required")
        for source, opts, name in [
            ("color=green:s=160x90", ["-frames:v", "1"], "ref.jpg"),
            ("color=red:s=160x90:d=4", [], "clip.mp4"),
            ("sine=d=0.4", [], "line.wav"),
        ]:
            movie.execute(
                ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", source, *opts, str(self.root / name)]
            )

    def read_stem(self, result, name):
        path = Path(result["audio"]) / f"{name}.wav"
        raw = subprocess.check_output(
            ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-f", "f32le", "-"]
        )
        data = array("f", raw)
        self.assertEqual(len(data), result["frames"] * 2000)
        return data

    def test_local_stems_qa_and_tail_frame(self):
        self.fixtures()
        self.spec["shots"] = [
            {
                "id": "view",
                "clip": "clip.mp4",
                "seconds": 2,
                "speech": {"file": "line.wav", "at": 0.3},
            }
        ]
        self.spec["stems"] = True
        self.spec["output_resolution"] = "360p"
        self.spec.pop("music")
        result = self.invoke("run")
        self.assertEqual(result["seconds"], 2)
        self.assertTrue(Path(result["output"]).is_file())
        self.assertTrue(any(self.read_stem(result, "dialogue")))

        qa_out = self.root / "qa.jpg"
        package.build_qa_sheet(Path(result["output"]), qa_out, cols=2, rows=2, thumb_width=160)
        self.assertTrue(qa_out.is_file() and qa_out.stat().st_size > 500)

        tail_out = self.root / "tail.jpg"
        extract_last_frame.extract_last_frame(Path(result["output"]), tail_out)
        self.assertTrue(tail_out.is_file() and tail_out.stat().st_size > 1000)

    def test_generation_and_resume_standalone(self):
        self.fixtures()
        self.spec["shots"][0] = {
            "id": "open",
            "seconds": 1,
            "image": {"provider": "nano", "prompt": "Station"},
        }
        calls = []
        balances = iter([100, 100, 94, 94, 94, 94, 94, 88])
        real = movie.execute

        def fake(cmd, **kwargs):
            if "--help" in cmd and "video" in cmd:
                return "--max-credits --out-file --project --profile --duration --ref"
            if "--help" in cmd or "--check" in cmd or cmd[0] in ("ffmpeg", "ffprobe"):
                return real(cmd, **kwargs)
            if "credits" in cmd:
                return json.dumps({"credits": next(balances), "profile": "fixture", "authenticated": True})
            if "models" in cmd:
                return json.dumps({"video": {"models": [{"aliases": ["omni-1.2-flash"], "durations": [4]}]}})
            calls.append(cmd)
            if "video" in cmd:
                path = Path(cmd[cmd.index("--out-file") + 1])
                if len(calls) == 5:
                    raise ValueError("interrupted")
                shutil.copyfile(self.root / "clip.mp4", path)
                return json.dumps({"succeeded": True, "media_id": "test", "quoted_credits": 7})
            path = Path(cmd[cmd.index("-o") + 1])
            shutil.copyfile(self.root / ("line.wav" if path.suffix == ".wav" else "ref.jpg"), path)
            return ""

        with (
            patch.object(movie, "__file__", str(self.manifest)),
            patch.object(movie, "execute", side_effect=fake),
            patch.dict(os.environ, {"GEMINI_API_KEY": "fixture-only"}),
        ):
            with self.assertRaisesRegex(ValueError, "interrupted"):
                self.invoke("run", "--generate")
            result = self.invoke("run", "--generate", "--retry", "exit-video")
            self.assertEqual(result["actual_total"], 12)
            self.assertEqual(result["this_run"]["actual_total"], 6)
            self.assertTrue(all(j["action"] == "reuse" for j in self.invoke()["jobs"]))

    def test_review_studio_and_issue_validator(self):
        example_proj = REPO / "examples/lvyinv-90s"
        report = review.inspect_target(example_proj, skip_media=True)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["issue_count"], 1)
        item = report["issues"][0]
        self.assertEqual(item["title"], "绿衣女")
        self.assertEqual(item["issue_number"], "01")
        self.assertEqual(item["media"]["assets_total"], 10)
        self.assertEqual(item["media"]["clips_total"], 14)

        # Verify validator rejects cross-issue traversal, broken refs, duplicate IDs, and email leaks
        lib = self.root / "films_lib"
        ep1 = lib / "001-bad"
        ep2 = lib / "002-dup"
        ep1.mkdir(parents=True)
        ep2.mkdir(parents=True)
        bad_payload = {
            "schema_version": "1.0",
            "id": "same-id",
            "title": "Bad Issue",
            "issue": {"number": "01", "date": "2026-12-31", "status": "lookdev"},
            "logline": "Contact test@example.com",
            "aspect": "16:9",
            "palette": [{"name": "Night", "hex": "#1A2634"}],
            "assets": [{"id": "A1", "role": "Hero", "file": "../002-dup/secret.jpg"}],
            "shots": [{"id": "S1", "scene": "Open", "duration": 5, "action": "Walk", "refs": ["MISSING_REF"]}],
        }
        (ep1 / "project.json").write_text(json.dumps(bad_payload), encoding="utf-8")
        (ep2 / "project.json").write_text(json.dumps({**bad_payload, "logline": "Second"}), encoding="utf-8")
        bad_report = validate_issue.validate_target(lib, skip_media=True)
        self.assertFalse(bad_report["ok"])
        joined = json.dumps(bad_report, ensure_ascii=False)
        self.assertIn("path traversal", joined)
        self.assertIn("unknown asset reference", joined)
        self.assertIn("email address", joined)
        self.assertIn("Duplicate issue id", joined)

        self.assertTrue((REPO / "studio/src/view/lobbyView.ts").is_file())
        phases_text = (REPO / "studio/src/model/phases.ts").read_text(encoding="utf-8")
        for label in ("剧作分镜", "视觉定调", "角色音色", "每日样片", "精剪混录", "母版交付"):
            self.assertIn(label, phases_text)
        self.assertNotIn("第一关", phases_text)
        self.assertNotIn("关卡", phases_text)

    def test_init_issue_scaffolder_and_auto_numbering(self):
        lib = self.root / "new_films"
        ep1 = init_issue.create_issue(lib, slug="first-tale", title="首部短片", english_title="First Tale")
        ep2 = init_issue.create_issue(lib, slug="second-tale", title="第二部", tags=["科幻", "24FPS"])
        self.assertEqual(ep1.name, "001-first-tale")
        self.assertEqual(ep2.name, "002-second-tale")
        for sub in ("keyframes", "assets", "voices", "clips", "audio", "output/stems", "production"):
            self.assertTrue((ep1 / sub).is_dir())
            self.assertTrue((ep2 / sub).is_dir())
        report = validate_issue.validate_target(lib, skip_media=True)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["issue_count"], 2)
        nums = sorted(item["issue_number"] for item in report["issues"])
        self.assertEqual(nums, ["01", "02"])

    def test_publish_cf_classifier_and_incremental_state(self):
        lib = self.root / "publish_lib"
        ep = lib / "001-demo"
        for sub in ("keyframes", "assets", "voices", "clips", "audio", "output/stems", "production"):
            (ep / sub).mkdir(parents=True)

        (ep / "keyframes/KF_SHOT_01.png").write_bytes(b"kf-bytes")
        (ep / "assets/CHAR_01.jpg").write_bytes(b"asset-bytes")
        (ep / "voices/VOICE_01.wav").write_bytes(b"voice-bytes")
        (ep / "clips/SHOT_01.mp4").write_bytes(b"clip-bytes")
        (ep / "clips/SHOT_01_unused_take.mp4").write_bytes(b"unused-take")
        (ep / "audio/raw_score.wav").write_bytes(b"raw-audio")
        (ep / "output/master.mp4").write_bytes(b"master-bytes")
        (ep / "output/cover_3x4.jpg").write_bytes(b"cover-bytes")
        (ep / "output/poster_3x4_master.png").write_bytes(b"lossless-poster")
        (ep / "output/qa_contact_sheet.jpg").write_bytes(b"qa-bytes")
        (ep / "output/stems/mix.wav").write_bytes(b"mix-bytes")
        (ep / "production/build.py").write_text("print('local')", encoding="utf-8")

        manifest = {
            "schema_version": "1.0",
            "id": "001-demo",
            "title": "云端发布测试",
            "issue": {"number": "01", "date": "2026-12-31", "status": "mastered"},
            "logline": "测试 R2 与 Worker 自动分类",
            "aspect": "16:9",
            "fps": 24,
            "poster": "output/cover_3x4.jpg",
            "palette": [{"name": "Night", "hex": "#1A2634"}],
            "assets": [{"id": "CHAR_01", "role": "主角", "file": "assets/CHAR_01.jpg"}],
            "cast": [
                {
                    "id": "VOICE_01",
                    "character": "主角",
                    "avatar_asset": "CHAR_01",
                    "sample_audio": "voices/VOICE_01.wav",
                }
            ],
            "shots": [
                {
                    "id": "SHOT_01",
                    "scene": "开场",
                    "duration": 6,
                    "action": "步入古寺",
                    "keyframe": "keyframes/KF_SHOT_01.png",
                    "refs": ["CHAR_01"],
                    "clip": "clips/SHOT_01.mp4",
                }
            ],
            "cut": {
                "video": "output/master.mp4",
                "cover": "output/cover_3x4.jpg",
                "qa_sheet": "output/qa_contact_sheet.jpg",
                "stems": [{"id": "mix", "label": "总混音", "file": "output/stems/mix.wav"}],
            },
            "delivery": {
                "video": "output/master.mp4",
                "cover": "output/cover_3x4.jpg",
                "qa_sheet": "output/qa_contact_sheet.jpg",
            },
        }
        (ep / "project.json").write_text(json.dumps(manifest), encoding="utf-8")

        plan = publish_cf.classify_library(
            lib,
            worker_name="demo-worker",
            domain="studio.example.com",
            r2_bucket="demo-bucket",
            cdn_base="https://cdn.example.com",
            r2_prefix="films",
            d1_name="demo-db",
            d1_id="00000000-0000-4000-8000-000000000001",
        )

        r2_rels = sorted(item.rel_path for item in plan.r2_items)
        self.assertEqual(
            r2_rels,
            [
                "assets/CHAR_01.jpg",
                "clips/SHOT_01.mp4",
                "keyframes/KF_SHOT_01.png",
                "output/cover_3x4.jpg",
                "output/master.mp4",
                "output/qa_contact_sheet.jpg",
                "output/stems/mix.wav",
                "voices/VOICE_01.wav",
            ],
        )
        self.assertTrue(all(item.action == "upload" for item in plan.r2_items))

        excluded_rels = {item.rel_path: item.reason for item in plan.excluded_items}
        self.assertIn("audio/raw_score.wav", excluded_rels)
        self.assertIn("output/poster_3x4_master.png", excluded_rels)
        self.assertIn("production/build.py", excluded_rels)
        self.assertIn("clips/SHOT_01_unused_take.mp4", excluded_rels)
        self.assertIn("project.json", excluded_rels)

        self.assertEqual(len(plan.d1_records), 1)
        rec = plan.d1_records[0]
        self.assertEqual(rec.action, "upsert")
        self.assertEqual(rec.sort_num, 1)
        summary = json.loads(rec.summary_json)
        self.assertTrue(summary["posterUrl"].startswith("https://cdn.example.com/films/001-demo/output/cover_3x4.jpg?v="))
        detail = json.loads(rec.detail_json)["project"]
        self.assertTrue(detail["shots"][0]["keyframe_src"].startswith("https://cdn.example.com/films/001-demo/keyframes/KF_SHOT_01.png?v="))
        self.assertTrue(detail["cast"][0]["sample_audio_src"].startswith("https://cdn.example.com/films/001-demo/voices/VOICE_01.wav?v="))
        self.assertTrue(detail["cast"][0]["avatar_src"].startswith("https://cdn.example.com/films/001-demo/assets/CHAR_01.jpg?v="))

        # Verify SQL migration + parameterized D1 upsert executes cleanly in SQLite
        import sqlite3

        conn = sqlite3.connect(":memory:")
        conn.executescript((REPO / "studio/migrations/0001_init.sql").read_text(encoding="utf-8"))
        body = publish_cf.build_upsert_body(rec, 1798683600000)
        conn.execute(body["sql"], body["params"])
        row = conn.execute("SELECT id, sort_num, status, title FROM issues WHERE id = ?", ("001-demo",)).fetchone()
        conn.close()
        self.assertEqual(row, ("001-demo", 1, "mastered", "云端发布测试"))

        # Incremental SHA-256 sync state should skip unchanged R2 + D1 items and re-sync modified ones
        publish_cf.save_publish_state(
            lib,
            {
                "version": 1,
                "buckets": {
                    "demo-bucket": {
                        item.r2_key: {"sha256": item.sha256, "size_bytes": item.size_bytes}
                        for item in plan.r2_items
                    }
                },
                "d1": {
                    "00000000-0000-4000-8000-000000000001": {
                        rec.issue_id: {"content_sha256": rec.content_sha256}
                    }
                },
            },
        )
        plan_cached = publish_cf.classify_library(
            lib,
            worker_name="demo-worker",
            domain="studio.example.com",
            r2_bucket="demo-bucket",
            cdn_base="https://cdn.example.com",
            r2_prefix="films",
            d1_name="demo-db",
            d1_id="00000000-0000-4000-8000-000000000001",
        )
        self.assertTrue(all(item.action == "skip" for item in plan_cached.r2_items))
        self.assertEqual(plan_cached.d1_records[0].action, "skip")

        (ep / "clips/SHOT_01.mp4").write_bytes(b"clip-bytes-v2")
        plan2 = publish_cf.classify_library(
            lib,
            worker_name="demo-worker",
            domain="studio.example.com",
            r2_bucket="demo-bucket",
            cdn_base="https://cdn.example.com",
            r2_prefix="films",
            d1_name="demo-db",
            d1_id="00000000-0000-4000-8000-000000000001",
        )
        by_rel = {item.rel_path: item.action for item in plan2.r2_items}
        self.assertEqual(by_rel["clips/SHOT_01.mp4"], "upload")
        self.assertEqual(by_rel["assets/CHAR_01.jpg"], "skip")
        self.assertEqual(sum(1 for a in by_rel.values() if a == "upload"), 1)
        # Because clip ?v=<sha8> changed inside detail_json, D1 record automatically flips to upsert
        self.assertEqual(plan2.d1_records[0].action, "upsert")

        plan_forced = publish_cf.classify_library(
            lib,
            worker_name="demo-worker",
            domain="studio.example.com",
            r2_bucket="demo-bucket",
            cdn_base="https://cdn.example.com",
            r2_prefix="films",
            d1_name="demo-db",
            d1_id="00000000-0000-4000-8000-000000000001",
            force_r2=True,
            force_d1=True,
        )
        self.assertTrue(all(item.action == "upload" for item in plan_forced.r2_items))
        self.assertEqual(plan_forced.d1_records[0].action, "upsert")

        # Verify only_mastered skips WIP issues (e.g. status='casting') while keeping mastered issues
        ep_wip = lib / "002-wip"
        (ep_wip / "keyframes").mkdir(parents=True)
        (ep_wip / "keyframes/KF_01.png").write_bytes(b"wip-kf")
        (ep_wip / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "id": "002-wip",
                    "title": "制作中测试",
                    "issue": {"number": "02", "date": "2026-12-31", "status": "casting"},
                    "logline": "制作中，不应上生产",
                    "aspect": "16:9",
                    "palette": [{"name": "Mist", "hex": "#DCE6F2"}],
                    "shots": [{"id": "SHOT_01", "scene": "开场", "duration": 6, "action": "测试", "keyframe": "keyframes/KF_01.png"}],
                }
            ),
            encoding="utf-8",
        )
        plan_mastered_only = publish_cf.classify_library(
            lib,
            worker_name="demo-worker",
            domain="studio.example.com",
            r2_bucket="demo-bucket",
            cdn_base="https://cdn.example.com",
            r2_prefix="films",
            d1_name="demo-db",
            d1_id="00000000-0000-4000-8000-000000000001",
            only_mastered=True,
        )
        self.assertEqual([r.issue_id for r in plan_mastered_only.d1_records], ["001-demo"])
        self.assertEqual(len(plan_mastered_only.skipped_issues), 1)
        self.assertEqual(plan_mastered_only.skipped_issues[0]["id"], "002-wip")
        self.assertEqual(plan_mastered_only.skipped_issues[0]["status"], "casting")
        self.assertFalse(any(i.issue_id == "002-wip" for i in plan_mastered_only.r2_items))

        plan_all = publish_cf.classify_library(
            lib,
            worker_name="demo-worker",
            domain="studio.example.com",
            r2_bucket="demo-bucket",
            cdn_base="https://cdn.example.com",
            r2_prefix="films",
            d1_name="demo-db",
            d1_id="00000000-0000-4000-8000-000000000001",
            only_mastered=False,
        )
        self.assertEqual(sorted(r.issue_id for r in plan_all.d1_records), ["001-demo", "002-wip"])

        # Real PNG/JPEG inputs should automatically produce responsive WebP/JPEG thumbnails
        if shutil.which("ffmpeg") and (shutil.which("cwebp") or shutil.which("magick")):
            real_lib = self.root / "real_img_lib"
            real_ep = real_lib / "001-img"
            for sub in ("keyframes", "assets", "output"):
                (real_ep / sub).mkdir(parents=True)
            movie.execute(
                ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=blue:s=1600x900", "-frames:v", "1", str(real_ep / "keyframes/KF_01.png")]
            )
            movie.execute(
                ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=green:s=1200x1600", "-frames:v", "1", str(real_ep / "output/cover_3x4.jpg")]
            )
            (real_ep / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "id": "001-img",
                        "title": "缩略图测试",
                        "issue": {"number": "01", "date": "2026-12-31", "status": "preprod"},
                        "logline": "测试响应式缩略图生成",
                        "aspect": "16:9",
                        "poster": "output/cover_3x4.jpg",
                        "palette": [{"name": "Blue", "hex": "#1A2634"}],
                        "shots": [{"id": "SHOT_01", "scene": "开场", "duration": 5, "action": "测试", "keyframe": "keyframes/KF_01.png"}],
                    }
                ),
                encoding="utf-8",
            )
            tplan = publish_cf.classify_library(
                real_lib,
                worker_name="demo-worker",
                domain="studio.example.com",
                r2_bucket="demo-bucket",
                cdn_base="https://cdn.example.com",
                r2_prefix="films",
                d1_name="demo-db",
                d1_id="00000000-0000-4000-8000-000000000001",
            )
            thumb_items = [i for i in tplan.r2_items if i.category == "thumbs"]
            self.assertEqual(len(thumb_items), 3)  # KF w480 + KF w2560 + poster w1200
            tsum = json.loads(tplan.d1_records[0].summary_json)
            tdet = json.loads(tplan.d1_records[0].detail_json)["project"]
            self.assertIn("_thumbs/output__cover_3x4__w1200.webp", tsum["posterThumbUrl"])
            self.assertIn("_thumbs/keyframes__KF_01__w2560.webp", tdet["shots"][0]["keyframe_preview_src"])
            self.assertIn("_thumbs/keyframes__KF_01__w480.webp", tdet["shots"][0]["keyframe_thumb_src"])
            self.assertEqual(publish_cf.read_image_width(real_ep / "keyframes/KF_01.png"), 1600)
            self.assertEqual(publish_cf.read_image_width(real_ep / "output/cover_3x4.jpg"), 1200)


if __name__ == "__main__":
    unittest.main()
