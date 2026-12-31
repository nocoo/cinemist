import hashlib
import json
import math
import re
from pathlib import Path

FPS = 24
SAMPLE_RATE = 48000
BUSES = {
    "dialogue": "speech",
    "narration": "speech",
    "score": "music",
    "ambience": "ambience",
    "foley": "foley",
}
SIZES = {"360p": (640, 360), "720p": (1280, 720), "1080p": (1920, 1080)}

SKILLS = {
    "gpt": "image-generation-gpt",
    "nano": "image-generation-nano-banana",
    "speech": "speech-generation-gemini",
    "music": "music-generation-lyria",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(obj, allowed):
    require(isinstance(obj, dict), "Expected an object")
    extra = obj.keys() - set(allowed.split())
    require(not extra, f"Unknown fields: {sorted(extra)}")


def text(value):
    require(
        isinstance(value, str)
        and value.strip()
        and chr(0) not in value
        and len(value.encode()) < 100000,
        "Expected nonempty UTF-8 text under 100 KB",
    )
    return value


def token(value):
    require(
        re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_.-]{0,100}", text(value)),
        "Invalid identifier",
    )
    return value


def number(value, limit=None):
    require(
        type(value) in (int, float) and 0 <= value < math.inf,
        "Expected a nonnegative finite number",
    )
    if limit is not None:
        require(value <= limit, f"Expected number between 0 and {limit}")
    return value


def samples(seconds):
    return round(seconds * SAMPLE_RATE)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def shot_length(shot):
    require(("seconds" in shot) != ("frames" in shot), "Choose seconds or frames")
    if "frames" in shot:
        frames = shot["frames"]
        require(type(frames) is int and frames > 0, "Use positive whole frames")
        return frames
    seconds = shot["seconds"]
    require(type(seconds) is int and seconds > 0, "Use positive whole seconds")
    return seconds * FPS


def speech_options(config, cast):
    if "speaker" in config:
        speaker = token(config["speaker"])
        require(speaker in cast, f"Unknown speaker: {speaker}")
        require("voice" not in config, "Choose speaker or voice")
        options = cast[speaker].copy()
    else:
        options = {}
        if "voice" in config:
            options["voice"] = text(config["voice"])
    if "style" in config:
        direction = text(config["style"])
        options["style"] = (
            text(f"{options['style']} {direction}") if "style" in options else direction
        )
    return options


def flow_options(flow, shot, frame, end_frame, video_mode, ref_count, has_end_frame):
    fields(flow, "project profile max_credits agent_composer")
    video = shot["video"]
    fields(video, "prompt model resolution duration refs end_frame chain_from")
    cap = flow["max_credits"]
    require(type(cap) is int and cap >= 0, "Set Flow max_credits per shot")
    duration = video.get("duration", shot.get("seconds"))
    require(
        type(duration) is int and 3 <= duration <= 15,
        "Set video.duration to 3–15 whole seconds",
    )
    require(end_frame <= duration * FPS, "Edit exceeds Flow take")
    require(
        re.fullmatch("[A-Za-z0-9-]{1,128}", text(flow["project"])),
        "Invalid Flow project ID",
    )
    default_model = "omni-1.2-flash" if video_mode == "r2v" else ("veo-lite" if frame else "")
    model = video.get("model", default_model)
    if model.startswith("veo-"):
        require(duration in (4, 6, 8), "Use 4/6/8 seconds for Veo")
        require(ref_count <= 3, "Veo supports at most 3 reference images")
    elif model.startswith("omni-"):
        require(ref_count <= 7, "Omni supports at most 7 reference images")
        if has_end_frame:
            require(duration <= 10, "Two-frame interpolation supports at most 10 seconds")
    options = {
        "project": flow["project"],
        "profile": token(flow["profile"]),
        "max_credits": cap,
        "duration": duration,
        "video_mode": video_mode,
    }
    if "agent_composer" in flow:
        require(type(flow["agent_composer"]) is bool, "Use true or false for agent_composer")
        if flow["agent_composer"]:
            options["agent_composer"] = True
    if "resolution" in video:
        require(
            video["resolution"] in ("360p", "720p") and model.startswith("omni-"),
            "Specify an Omni model for 360p or 720p",
        )
        options["resolution"] = video["resolution"]
    return options


def compile_plan(manifest):
    spec = json.loads(manifest.read_text(encoding="utf-8"))
    fields(
        spec,
        "intent audience continuity aspect shots flow music cast cues output_resolution stems mode",
    )
    brief = {key: text(spec[key]) for key in ("intent", "audience", "continuity")}
    mode = spec.get("mode", "auto")
    require(mode in ("auto", "semi-auto"), "Use auto or semi-auto for mode")
    aspect = spec.get("aspect", "16:9")
    require(aspect in ("16:9", "9:16"), "Use 16:9 or 9:16")
    resolution = text(spec.get("output_resolution", "720p"))
    require(resolution in SIZES, "Use 360p, 720p or 1080p for output_resolution")
    stems = spec.get("stems", False)
    require(type(stems) is bool, "Use true or false for stems")
    cast = spec.get("cast", {})
    require(isinstance(cast, dict), "Expected a cast by speaker ID")
    for speaker, actor in cast.items():
        token(speaker)
        fields(actor, "voice style")
        text(actor["voice"])
        if "style" in actor:
            text(actor["style"])
    require(isinstance(spec["shots"], list) and spec["shots"], "Provide shots")
    inputs = {}
    jobs = []
    timeline = []
    tracks = []
    ids = set()
    shot_sources = {}
    cursor = 0

    def asset(name, kind):
        relative = Path(text(name))
        path = (manifest.parent / relative).resolve()
        require(
            not relative.is_absolute()
            and path.is_relative_to(manifest.parent)
            and path.is_file(),
            f"Expected project file: {name}",
        )
        key = f"{kind}:{relative}"
        if key not in inputs:
            inputs[key] = {"path": str(path), "kind": kind, "sha256": digest(path)}
        return key

    def job(name, provider, config, refs, **options):
        if "model" in config:
            model = text(config["model"])
            require(
                re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9._/-]*", model), "Invalid model ID"
            )
            options["model"] = model
        prompt = text(config["text" if provider == "speech" else "prompt"])
        if provider in ("gpt", "nano", "flow", "flow-image"):
            prompt = text(brief["continuity"] + "\n" + prompt)
            options["aspect"] = aspect
        jobs.append(
            {
                "id": name,
                "provider": provider,
                "prompt": prompt,
                "inputs": refs,
                "options": options,
            }
        )
        return name

    def audio(name, bus, config, origin, duration):
        common = "at end gain fade_in fade_out "
        kind = BUSES[bus]
        if "file" in config:
            fields(config, common + "file source_at")
            source = asset(config["file"], "audio")
        elif kind == "speech":
            fields(config, common + "text speaker voice style model")
            source = job(name, kind, config, [], **speech_options(config, cast))
        else:
            require(kind == "music", f"Provide a local file for {bus}")
            fields(config, common + "prompt model")
            source = job(name, kind, config, [])
        at = number(config.get("at", 0), duration)
        end = number(config.get("end", duration), duration)
        length = samples(origin + end) - samples(origin + at)
        require(length > 0, "Audio starts outside edit")
        fade_in = number(config.get("fade_in", 0), duration)
        fade_out = number(config.get("fade_out", 0), duration)
        require(samples(fade_in) + samples(fade_out) <= length, "Fades exceed cue")
        gain = number(config.get("gain", 0.2 if kind == "music" else 1), 4)
        tracks.append(
            {
                "id": name,
                "bus": bus,
                "source": source,
                "source_at": number(config.get("source_at", 0)),
                "start": origin + at,
                "gain": gain,
                "end": origin + end,
                "fade_in": fade_in,
                "fade_out": fade_out,
                "kind": kind,
            }
        )

    for shot in spec["shots"]:
        fields(
            shot,
            "id scene beat seconds frames in_frame clip image video overlay speech sound",
        )
        name = token(shot["id"])
        require(name.lower() not in ids, "Duplicate shot ID")
        ids.add(name.lower())
        frames = shot_length(shot)
        in_frame = shot.get("in_frame", 0)
        require(type(in_frame) is int and in_frame >= 0, "Use a nonnegative in_frame")
        require(
            ("clip" in shot) != ("image" in shot or "video" in shot),
            "Choose clip or image/video",
        )
        frame = None
        if "image" in shot:
            image = shot["image"]
            if "file" in image:
                fields(image, "file")
                frame = asset(image["file"], "image")
            else:
                fields(image, "provider model prompt refs")
                provider = image.get("provider", "gpt")
                require(provider in ("gpt", "nano", "flow"), "Choose gpt, nano or flow")
                refs = image.get("refs", [])
                require(isinstance(refs, list), "Expected reference list")
                img_opts = {}
                if provider == "flow":
                    require("flow" in spec, "Set top-level flow for flow image provider")
                    fields(spec["flow"], "project profile max_credits agent_composer")
                    img_opts["project"] = text(spec["flow"]["project"])
                    img_opts["profile"] = token(spec["flow"]["profile"])
                    provider_key = "flow-image"
                else:
                    provider_key = provider
                frame = job(
                    name + "-image",
                    provider_key,
                    image,
                    [asset(ref, "image") for ref in refs],
                    **img_opts,
                )
        if "video" in shot:
            require("flow" in spec, "Set top-level flow for video generation")
            video = shot["video"]
            vid_refs = video.get("refs", [])
            require(isinstance(vid_refs, list), "Expected video.refs list")
            end_frame_path = video.get("end_frame")
            chain_from = video.get("chain_from")
            require(
                not (vid_refs and end_frame_path),
                "Choose either video.refs (r2v) or video.end_frame (two-frame i2v)",
            )
            require(
                not (vid_refs and frame),
                "Put all reference images in video.refs for r2v, or omit video.refs for i2v",
            )
            if chain_from is not None:
                chain_id = token(chain_from)
                require(chain_id in shot_sources, f"Unknown earlier shot for chain_from: {chain_id}")
                require(
                    not frame,
                    "Omit shot.image when chaining start frame from chain_from",
                )
            if end_frame_path is not None:
                require(
                    frame is not None or chain_from is not None,
                    "video.end_frame requires shot.image or video.chain_from as the starting frame",
                )

            ref_keys = []
            if chain_from is not None:
                ref_keys.append(shot_sources[token(chain_from)])
            if vid_refs:
                video_mode = "r2v"
                ref_keys.extend(asset(ref, "image") for ref in vid_refs)
            elif frame is not None or chain_from is not None:
                video_mode = "i2v"
                if frame is not None:
                    ref_keys.append(frame)
                if end_frame_path is not None:
                    ref_keys.append(asset(end_frame_path, "image"))
            else:
                video_mode = "t2v"

            opts = flow_options(
                spec["flow"],
                shot,
                frame or chain_from,
                in_frame + frames,
                video_mode,
                len(ref_keys) if video_mode == "r2v" else 0,
                end_frame_path is not None,
            )
            if chain_from is not None:
                opts["chain_from"] = token(chain_from)
            if end_frame_path is not None:
                opts["has_end_frame"] = True
            source = job(name + "-video", "flow", video, ref_keys, **opts)
        elif frame:
            require(in_frame == 0, "A still image starts at frame zero")
            source = frame
        else:
            source = asset(shot["clip"], "video")
        shot_sources[name] = source
        cut = {
            "id": name,
            "source": source,
            "still": bool(frame and "video" not in shot),
            "in_frame": in_frame,
            "start_frame": cursor,
            "frames": frames,
            "start": cursor / FPS,
            "seconds": frames / FPS,
            "sound": number(shot.get("sound", 1), 4),
        }
        for key in ("scene", "beat"):
            if key in shot:
                cut[key] = text(shot[key])
        if "overlay" in shot:
            overlay = text(shot["overlay"])
            suffix = Path(overlay).suffix.lower()
            require(suffix in (".png", ".mov"), "Use a transparent PNG or MOV overlay")
            cut["overlay"] = asset(overlay, "image" if suffix == ".png" else "video")
        timeline.append(cut)
        if "speech" in shot:
            audio(
                name + "-speech", "dialogue", shot["speech"], cursor / FPS, frames / FPS
            )
        cursor += frames
    if "music" in spec:
        audio("score", "score", spec["music"], 0, cursor / FPS)
    cues = spec.get("cues", [])
    require(isinstance(cues, list), "Expected a cue list")
    cue_ids = set()
    for cue in cues:
        require(isinstance(cue, dict), "Expected a cue object")
        config = cue.copy()
        name = token(config.pop("id"))
        require(name.lower() not in cue_ids, "Duplicate cue ID")
        cue_ids.add(name.lower())
        bus = text(config.pop("bus"))
        require(bus in BUSES, f"Unknown audio bus: {bus}")
        audio(name + "-cue", bus, config, 0, cursor / FPS)
    return {
        "brief": brief,
        "mode": mode,
        "aspect": aspect,
        "output_resolution": resolution,
        "stems": stems,
        "fps": FPS,
        "frames": cursor,
        "inputs": inputs,
        "jobs": jobs,
        "timeline": timeline,
        "tracks": tracks,
        "seconds": cursor / FPS,
    }
