#!/usr/bin/env python3.11
import argparse
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from extract_last_frame import extract_last_frame
from media import execute, probe, render, validate_edit
from plan import SKILLS, compile_plan, digest, require

KINDS = {
    "gpt": "image",
    "nano": "image",
    "flow-image": "image",
    "flow": "video",
    "speech": "audio",
    "music": "audio",
}
EXT = {"image": "png", "video": "mp4", "audio": "wav"}
GEMINI_HELPER = Path(__file__).resolve().parent / "gemini_media.py"


def flow_cli():
    return (
        ["gflow"]
        if shutil.which("gflow")
        else ["uv", "tool", "run", "--offline", "--from", "gflow-cli", "gflow"]
    )


def flow_json(cmd, *, extra_env=None):
    raw = execute([*flow_cli(), *cmd[:2], "--json", *cmd[2:]], extra_env=extra_env)
    for index, line in enumerate(raw.splitlines()):
        if line.startswith("{"):
            try:
                return json.loads("\n".join(raw.splitlines()[index:]))
            except json.JSONDecodeError:
                continue
    raise ValueError("Expected gflow JSON")


def balance(profile):
    result = flow_json(["credits", "user", "--profile", profile])
    require(
        result["authenticated"]
        and result["profile"] == profile
        and type(result["credits"]) is int,
        "Check gflow account and session",
    )
    return result["credits"]


def skill_script(provider, skills):
    if skills and provider in SKILLS:
        cand = skills / ("system0-" + SKILLS[provider]) / "scripts/generate.py"
        if cand.is_file():
            return cand
    return None


def resolve_inputs(job, paths, work_dir):
    resolved = []
    chain_from = job["options"].get("chain_from")
    for idx, key in enumerate(job["inputs"]):
        p = Path(paths[key])
        if idx == 0 and chain_from:
            tail = work_dir / f"{job['id']}_chain_tail.jpg"
            extract_last_frame(p, tail)
            resolved.append(str(tail))
        else:
            resolved.append(str(p))
    return resolved


def command(job, refs, path, skills):
    provider = job["provider"]
    opts = job["options"].copy()
    if provider == "flow":
        video_mode = opts.pop("video_mode", "i2v" if refs else "t2v")
        opts.pop("chain_from", None)
        has_end_frame = opts.pop("has_end_frame", False)
        opts.pop("agent_composer", None)
        cmd = ["video", video_mode, "--out-file", str(path)]
        for key, value in opts.items():
            cmd.append("--" + key.replace("_", "-") + "=" + str(value))
        if video_mode == "r2v":
            for ref in refs:
                cmd.extend(["--ref", ref])
            return [*cmd, "--", job["prompt"]]
        if video_mode == "i2v" and has_end_frame and len(refs) == 2:
            cmd.extend(["--initial-frame", refs[0], "--end-frame", refs[1]])
            return [*cmd, "--", job["prompt"]]
        return [*cmd, "--", *refs, job["prompt"]]

    if provider == "flow-image":
        img_mode = "i2i" if refs else "t2i"
        cmd = ["image", img_mode, "--out-file", str(path)]
        opts.setdefault("model", "nano3")
        for key, value in opts.items():
            cmd.append("--" + key.replace("_", "-") + "=" + str(value))
        for ref in refs:
            cmd.extend(["--ref", ref])
        return [*cmd, "--", job["prompt"]]

    custom = skill_script(provider, skills)
    if custom is not None:
        cmd = [sys.executable, str(custom), "-o", str(path)]
        if provider == "gpt":
            opts["size"] = "1536x864" if opts.pop("aspect") == "16:9" else "864x1536"
        for ref in refs:
            cmd.extend(["--image", ref])
        for key, value in opts.items():
            cmd.append("--" + key.replace("_", "-") + "=" + str(value))
        return [*cmd, "--", job["prompt"]]

    require(
        provider in ("nano", "speech", "music"),
        f"Provider '{provider}' requires a matching skill script in --skills.",
    )
    helper_kind = "image" if provider == "nano" else provider
    cmd = [sys.executable, str(GEMINI_HELPER), helper_kind, "-o", str(path)]
    for ref in refs:
        cmd.extend(["--image", ref])
    for key, value in opts.items():
        cmd.append("--" + key.replace("_", "-") + "=" + str(value))
    return [*cmd, "--", job["prompt"]]


def preflight(jobs, skills, root):
    for job in jobs:
        provider = job["provider"]
        if provider in ("flow", "flow-image"):
            continue
        custom = skill_script(provider, skills)
        if custom is not None:
            execute([sys.executable, str(custom), "--help"])
            if provider in ("speech", "music"):
                cmd = command(job, [], root / "check.wav", skills)
                execute([*cmd[:2], "--check", *cmd[2:]], gemini=True)
        else:
            require(
                provider in ("nano", "speech", "music"),
                f"Missing generator script for '{provider}'. Use provider 'nano'/'flow' or pass --skills.",
            )
            cmd = command(job, [], root / "check.wav", skills)
            execute([*cmd[:3], "--check", *cmd[3:]], gemini=True)

    flow_jobs = [j for j in jobs if j["provider"] in ("flow", "flow-image")]
    if flow_jobs:
        profile = flow_jobs[0]["options"]["profile"]
        balance(profile)
        videos = [j for j in jobs if j["provider"] == "flow"]
        if videos:
            modes = {j["options"].get("video_mode", "i2v" if j["inputs"] else "t2v") for j in videos}
            for mode in modes:
                help_text = execute([*flow_cli(), "video", mode, "--help"])
                required_flags = ("--max-credits", "--out-file", "--project", "--profile", "--duration")
                if mode == "r2v":
                    required_flags = (*required_flags, "--ref")
                require(
                    all(flag in help_text for flag in required_flags),
                    f"Update gflow-cli for video {mode} generation",
                )
            catalog = flow_json(["models", "list", "--profile", profile])["video"]["models"]
            for job in videos:
                opts = job["options"]
                vmode = opts.get("video_mode", "i2v" if job["inputs"] else "t2v")
                alias = opts.get("model", "omni-1.2-flash" if vmode == "r2v" else ("veo-lite" if job["inputs"] else None))
                if alias:
                    model = next((m for m in catalog if alias in m["aliases"]), None)
                    require(
                        model and opts["duration"] in model["durations"],
                        f"Check Flow model and duration: {alias}",
                    )
                    end = model.get("retires_on")
                    require(
                        not end or end > datetime.date.today().isoformat(),
                        f"Retired Flow model: {alias}",
                    )


def save(path, state):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as tmp:
        json.dump(state, tmp, indent=2)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, path)


def costs(records):
    rows = [r["flow"] for r in records if "flow" in r]
    spent = [r["before"] - r["after"] for r in rows if "after" in r]
    quotes = [r["quoted_credits"] for r in rows if r.get("quoted_credits") is not None]
    return {
        "flow": rows,
        "actual_total": sum(spent) if len(spent) == len(rows) else None,
        "quote_total": sum(quotes) if len(quotes) == len(rows) else None,
        "gemini_api_attempts": sum(
            r["provider"] in ("speech", "music", "nano") for r in records
        ),
    }


def generate(job, key, paths, skills, state, records):
    name = job["id"]
    provider = job["provider"]
    kind = KINDS[provider]
    folder = Path(tempfile.mkdtemp(prefix=name + "-", dir=state.parent))
    path = folder / (name + "." + EXT[kind])
    refs = resolve_inputs(job, paths, folder)
    cmd = command(job, refs, path, skills)
    record = {
        "id": name,
        "key": key,
        "provider": provider,
        "file": str(path.relative_to(state.parent)),
    }
    if provider in ("flow", "flow-image"):
        opts = job["options"]
        profile = opts["profile"]
        row = {
            "id": name,
            "project": opts["project"],
            "profile": profile,
            "seconds": opts.get("duration", 0),
            "model": opts.get("model"),
            "before": balance(profile),
        }
        record["flow"] = row
    records.append(record)
    save(state, records)
    try:
        if provider == "flow":
            extra_env = {"GFLOW_CLI_AGENT_CENTRIC_COMPOSER": "1"} if job["options"].get("agent_composer") else None
            try:
                result = flow_json(cmd, extra_env=extra_env)
                row.update(
                    media_id=result.get("media_id"),
                    quoted_credits=result.get("quoted_credits"),
                )
                require(
                    result.get("succeeded", result.get("status") == "ok") and row["media_id"],
                    "Check Flow generation history",
                )
            finally:
                try:
                    row["after"] = balance(profile)
                    row["spent"] = row["before"] - row["after"]
                    if row["seconds"]:
                        row["per_second"] = row["spent"] / row["seconds"]
                    if row["spent"] > 0:
                        row["similar_shots_remaining"] = row["after"] // row["spent"]
                except (ValueError, KeyError):
                    print(
                        "Check Flow balance manually. Post-submit balance unavailable.",
                        file=sys.stderr,
                    )
        elif provider == "flow-image":
            try:
                result = flow_json(cmd)
                imgs = result.get("images") or []
                if imgs and imgs[0].get("local_path"):
                    actual = Path(imgs[0]["local_path"])
                    if actual.exists():
                        path = actual
                row["media_id"] = imgs[0].get("media_name") if imgs else result.get("media_id")
            finally:
                try:
                    row["after"] = balance(profile)
                    row["spent"] = row["before"] - row["after"]
                except (ValueError, KeyError):
                    pass
        else:
            use_gemini = kind == "audio" or skill_script(provider, skills) is None
            execute(cmd, gemini=use_gemini)
        media = probe(path, kind)
        if kind == "image":
            suffix = {"mjpeg": ".jpg", "png": ".png", "webp": ".webp"}[
                media["video"]["codec_name"]
            ]
            if path.suffix.lower() != suffix:
                path = path.rename(path.with_suffix(suffix))
        record.update(file=str(path.relative_to(state.parent)), sha256=digest(path))
        return path, media
    finally:
        save(state, records)
        print(json.dumps(costs(records)), file=sys.stderr)


def inspect_job(job, root, records, paths):
    step = {
        **job,
        "output": job["id"] + "." + EXT[KINDS[job["provider"]]],
        "action": "generate",
    }
    if any(ref not in paths for ref in job["inputs"]):
        return step
    hashes = [digest(paths[ref]) for ref in job["inputs"]]
    options = job["options"].copy()
    options.pop("max_credits", None)
    request = {**job, "options": options}
    key = hashlib.sha256(
        json.dumps([request, hashes], sort_keys=True).encode()
    ).hexdigest()
    step["key"] = key
    prior = next((r for r in reversed(records) if r["key"] == key), None)
    if prior:
        path = root / prior["file"]
        require(path.resolve().is_relative_to(root), "Invalid checkpoint path")
        step["action"] = "reconcile"
        if prior.get("sha256") and path.is_file() and digest(path) == prior["sha256"]:
            paths[job["id"]] = path
            step.update(action="reuse", output=str(path))
    return step


def run(args, manifest, root):
    plan = compile_plan(manifest)
    state = root / "history.json"
    require(not state.is_symlink(), "Use a regular history file")
    records = json.loads(state.read_text()) if state.exists() else []
    previous_attempts = len(records)
    paths = {key: Path(item["path"]) for key, item in plan["inputs"].items()}
    jobs = plan["jobs"]
    plan["jobs"] = [inspect_job(job, root, records, paths) for job in jobs]
    pending = [j for j in plan["jobs"] if j["action"] != "reuse"]
    if args.mode == "plan":
        plan["history"] = costs(records)
        plan["flow_cap_total"] = sum(
            j["options"].get("max_credits", 0) for j in pending
        )
        plan["output"] = str(root / "movie.mp4")
        if plan["stems"]:
            plan["audio"] = str(root / "audio")
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return
    output = root / "movie.mp4"
    require(
        not os.path.lexists(output), "Archive the previous movie.mp4 before rendering"
    )
    if plan["stems"]:
        require(
            not os.path.lexists(root / "audio"),
            "Archive the previous audio folder before rendering",
        )
    for binary in ("ffmpeg", "ffprobe"):
        execute([binary, "-version"])
    encoders = execute(["ffmpeg", "-hide_banner", "-encoders"])
    require(
        " libx264 " in encoders and " aac " in encoders,
        "Install ffmpeg with libx264 and aac",
    )
    media = {
        key: probe(paths[key], item["kind"]) for key, item in plan["inputs"].items()
    }
    for job in plan["jobs"]:
        if job["action"] == "reuse":
            media[job["id"]] = probe(paths[job["id"]], KINDS[job["provider"]])
    validate_edit(plan, media)
    require(
        not pending or args.generate,
        "Inspect plan and pass --generate for pending requests",
    )
    for job in pending:
        require(
            job["action"] != "reconcile" or job["id"] in args.retry,
            f"Check billing and recover the asset or pass --retry {job['id']}",
        )
    with contextlib.ExitStack() as locks:
        if any(job["provider"] in ("flow", "flow-image") for job in pending):
            lock = locks.enter_context(Path(__file__).open("rb"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        preflight(pending, args.skills, root)
        for job in jobs:
            name = job["id"]
            if name in media:
                continue
            step = inspect_job(job, root, records, paths)
            if step["action"] == "reuse":
                media[name] = probe(paths[name], KINDS[job["provider"]])
            else:
                require(
                    step["action"] != "reconcile" or name in args.retry,
                    f"Check billing and recover the asset or pass --retry {name}",
                )
                print(f"Generating {name} via {job['provider']}", file=sys.stderr)
                paths[name], media[name] = generate(
                    job, step["key"], paths, args.skills, state, records
                )
            validate_edit(plan, media)
            if records and records[-1]["id"] == name and "flow" in records[-1]:
                require(
                    "after" in records[-1]["flow"],
                    "Check Flow balance before continuing",
                )
    result = render(plan, paths, media, output)
    result.update(costs(records))
    result["this_run"] = costs(records[previous_attempts:])
    print(json.dumps(result))


def main():
    parser = argparse.ArgumentParser(
        description="Plan or assemble a film from a JSON shot list"
    )
    parser.add_argument("mode", choices=["plan", "run"])
    parser.add_argument("file", type=Path)
    parser.add_argument("--skills", type=Path, default=Path.home() / ".agents/skills")
    parser.add_argument(
        "--generate", action="store_true", help="Submit pending generation jobs"
    )
    parser.add_argument(
        "--retry", action="append", default=[], help="Resubmit one reconciled job by ID"
    )
    args = parser.parse_args()
    manifest = args.file.resolve(strict=True)
    root = manifest.with_suffix(".build")
    require(not root.is_symlink(), "Use a local build directory")
    if args.mode == "plan":
        run(args, manifest, root)
    else:
        root.mkdir(exist_ok=True, mode=0o700)
        descriptor = os.open(root, os.O_RDONLY)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(args, manifest, root)
        finally:
            os.close(descriptor)


if __name__ == "__main__":
    try:
        main()
    except BlockingIOError:
        sys.exit("Another render owns this build directory or Flow session")
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
        sys.exit(f"Movie failed: {error}")
