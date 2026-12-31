import json
import os
import subprocess
import tempfile
from itertools import count
from pathlib import Path

from plan import BUSES, FPS, SAMPLE_RATE, SIZES, require, samples

SAMPLES_PER_FRAME = SAMPLE_RATE // FPS
ALPHA_FORMATS = ("rgba", "argb", "bgra", "abgr", "gbrap", "yuva", "ya", "pal8")
WAV_CODECS = {**dict.fromkeys(BUSES, "pcm_f32le"), "mix": "pcm_s24le"}


def execute(cmd, *, gemini=False, extra_env=None):
    env = os.environ.copy()
    if not gemini:
        env.pop("GEMINI_API_KEY", None)
    if extra_env:
        env.update(extra_env)
    try:
        result = subprocess.run(cmd, capture_output=True, env=env, check=False)
    except OSError as error:
        raise ValueError(
            f"Cannot start {cmd[0]}. Check installation and PATH."
        ) from error
    if result.returncode:
        hint = "Check installation, linked libraries and media."
        if "gflow" in cmd:
            hint = (
                "Check gflow installation, profile, account credits, project and model."
            )
        if gemini and "--check" in cmd:
            hint = "Check GEMINI_API_KEY, input and model."
        raise ValueError(f"{Path(cmd[0]).name} exited {result.returncode}. {hint}")
    return result.stdout.decode("utf-8")


SAFE_INPUT = [
    "-protocol_whitelist",
    "file",
    "-format_whitelist",
    "mov,matroska,webm,mp3,wav,flac,aac,ogg,png_pipe,jpeg_pipe,image2,webp_pipe",
]


def probe(path, kind):
    require(path.is_file() and not path.is_symlink(), f"Missing regular file: {path}")
    info = json.loads(
        execute(
            [
                "ffprobe",
                "-v",
                "error",
                *SAFE_INPUT,
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(path),
            ]
        )
    )
    streams = {}
    for stream in info["streams"]:
        if not stream.get("disposition", {}).get("attached_pic"):
            streams.setdefault(stream["codec_type"], stream)
    stream = streams.get("video" if kind == "image" else kind)
    require(stream, f"Expected {kind}: {path}")
    if kind == "image":
        require(
            stream["codec_name"] in ("png", "mjpeg", "webp")
            and info["format"]["format_name"]
            in ("png_pipe", "jpeg_pipe", "webp_pipe", "image2"),
            f"Expected PNG/JPEG/WebP: {path}",
        )
    else:
        duration = stream_seconds(path, stream, info["format"])
        require(duration > 0, f"Empty {kind}: {path}")
        stream["seconds"] = duration
    if kind == "image":
        execute(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                *SAFE_INPUT,
                "-i",
                str(path),
                "-frames:v",
                "1",
                "-f",
                "null",
                "-",
            ]
        )
    return streams


def stream_seconds(path, stream, container):
    if "duration" in stream:
        return float(stream["duration"])
    stamp = stream.get("tags", {}).get("DURATION", "")
    if stamp.count(":") == 2:
        hours, minutes, seconds = map(float, stamp.split(":"))
        return (
            hours * 3600 + minutes * 60 + seconds - float(stream.get("start_time", 0))
        )
    if container["nb_streams"] == 1 and "duration" in container:
        return float(container["duration"])
    timing = (
        ["-af", "asetpts=PTS-STARTPTS"]
        if stream["codec_type"] == "audio"
        else ["-vf", "setpts=PTS-STARTPTS"]
    )
    report = execute(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-nostats",
            "-progress",
            "pipe:1",
            *SAFE_INPUT,
            "-i",
            str(path),
            "-map",
            f"0:{stream['index']}",
            *timing,
            "-f",
            "null",
            "-",
        ]
    )
    progress = dict(line.split("=", 1) for line in report.splitlines() if "=" in line)
    return int(progress["out_time_us"]) / 1_000_000


def cue_length(track, stream):
    available = samples(stream["seconds"]) - samples(track["source_at"])
    window = samples(track["end"]) - samples(track["start"])
    name = track["id"]
    require(available > 0, f"{name} starts past the source audio")
    if track["kind"] == "speech":
        require(
            available <= window + samples(0.02),
            f"{name} speech exceeds edit. Adjust timing.",
        )
    length = min(available, window)
    require(
        samples(track["fade_in"]) + samples(track["fade_out"]) <= length,
        f"{name} fades exceed audio",
    )
    return length


def validate_edit(plan, media):
    horizontal, vertical = map(int, plan["aspect"].split(":"))
    for shot in plan["timeline"]:
        source = shot["source"]
        if source in media and not shot["still"]:
            require(
                round(media[source]["video"]["seconds"] * FPS)
                >= shot["in_frame"] + shot["frames"],
                f"{source} is shorter than its edit",
            )
        if "overlay" in shot:
            layer = media[shot["overlay"]]["video"]
            require(
                layer["width"] * vertical == layer["height"] * horizontal
                and layer["pix_fmt"].startswith(ALPHA_FORMATS),
                f"{shot['id']} overlay needs alpha and the full canvas aspect ratio",
            )
            if "seconds" in layer:
                require(
                    round(layer["seconds"] * FPS) >= shot["frames"],
                    f"{shot['id']} overlay is too short",
                )
    for track in plan["tracks"]:
        source = track["source"]
        if source in media:
            cue_length(track, media[source]["audio"])


def audio_filter(index, start, offset, length, gain, fade_in=0, fade_out=0):
    chain = [
        f"[{index}:a:0]aresample={SAMPLE_RATE}",
        "aformat=sample_fmts=fltp:channel_layouts=stereo",
        f"atrim=start_sample={offset}:end_sample={offset + length}",
        "asetpts=PTS-STARTPTS",
        f"volume={gain}",
    ]
    if fade_in:
        chain.append(f"afade=t=in:ss=0:ns={fade_in}")
    if fade_out:
        chain.append(f"afade=t=out:ss={length - fade_out}:ns={fade_out}")
    chain.append(f"adelay={start}S:all=1[a{index}]")
    return ",".join(chain)


def location_sound(index, shot, streams):
    if not shot["sound"] or "audio" not in streams:
        return None
    picture = float(streams["video"].get("start_time", 0))
    audio = float(streams["audio"].get("start_time", 0))
    offset = shot["in_frame"] * SAMPLES_PER_FRAME + samples(picture - audio)
    delay = max(0, -offset)
    length = shot["frames"] * SAMPLES_PER_FRAME - delay
    if length <= 0:
        return None
    return audio_filter(
        index,
        shot["start_frame"] * SAMPLES_PER_FRAME + delay,
        max(0, offset),
        length,
        shot["sound"],
    )


def mixdown(filters, buses, length, export):
    for bus, inputs in buses.items():
        filters.append(
            f"anullsrc=r={SAMPLE_RATE}:cl=stereo,atrim=end_sample={length}[{bus}_bed]"
        )
        mix = (
            f"[{bus}_bed]{''.join(inputs)}"
            f"amix=inputs={1 + len(inputs)}:duration=first:normalize=0"
        )
        if export:
            mix += f",asplit=2[{bus}_wav]"
        filters.append(mix + f"[{bus}]")
    mix = "".join(f"[{bus}]" for bus in buses)
    mix += f"amix=inputs={len(buses)}:duration=first:normalize=0,alimiter=latency=1"
    mix += f",apad=whole_len={length},atrim=end_sample={length}"
    if export:
        mix += ",asplit=2[mix_wav]"
    filters.append(mix + "[a]")


def verify_audio(folder, length):
    for name, codec in WAV_CODECS.items():
        audio = probe(folder / f"{name}.wav", "audio")["audio"]
        require(
            audio["codec_name"] == codec
            and audio["channels"] == 2
            and int(audio["sample_rate"]) == SAMPLE_RATE
            and int(audio["duration_ts"]) == length,
            f"Unexpected audio format or length: {name}",
        )


def verify_movie(movie, plan, width, height):
    streams = probe(movie, "video")
    video = streams["video"]
    audio = streams["audio"]
    require(
        video["width"] == width
        and video["height"] == height
        and video["r_frame_rate"] == f"{FPS}/1"
        and video["codec_name"] == "h264"
        and audio["codec_name"] == "aac"
        and int(audio["sample_rate"]) == SAMPLE_RATE
        and audio["channels"] == 2,
        "Unexpected render format",
    )
    require(int(video["nb_frames"]) == plan["frames"], "Unexpected frame count")
    require(
        all(
            abs(float(stream["duration"]) - plan["seconds"]) < 0.06
            for stream in (video, audio)
        ),
        "Unexpected render duration",
    )
    execute(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(movie),
            "-f",
            "null",
            "-",
        ]
    )


def render(plan, paths, media, output):
    width, height = SIZES[plan["output_resolution"]]
    if plan["aspect"] == "9:16":
        width, height = height, width
    length = plan["frames"] * SAMPLES_PER_FRAME
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-n",
        "-filter_complex_threads",
        "4",
    ]
    filters = []
    video = []
    buses = {bus: [] for bus in BUSES}
    indices = count()

    def picture_input(source, frames, still):
        if still:
            cmd.extend(["-loop", "1", "-framerate", str(FPS), "-t", str(frames / FPS)])
        cmd.extend([*SAFE_INPUT, "-threads", "1", "-i", str(paths[source])])
        return next(indices)

    for shot in plan["timeline"]:
        source = shot["source"]
        start = shot["in_frame"]
        end = start + shot["frames"]
        index = picture_input(source, end, shot["still"])
        label = f"[v{index}]"
        base = (
            f"[{index}:V:0]setpts=PTS-STARTPTS,fps={FPS},tpad=stop_mode=clone:stop_duration=0.1,"
            f"trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS,"
            f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1"
        )
        if "overlay" in shot:
            overlay = shot["overlay"]
            layer = picture_input(
                overlay, shot["frames"], plan["inputs"][overlay]["kind"] == "image"
            )
            filters.append(base + f"[plate{index}]")
            filters.append(
                f"[{layer}:V:0]setpts=PTS-STARTPTS,fps={FPS},scale={width}:{height},"
                f"setsar=1,format=yuva444p[layer{index}]"
            )
            base = f"[plate{index}][layer{index}]overlay=alpha=straight:format=yuv444:shortest=1"
        filters.append(base + f",format=yuv420p{label}")
        video.append(label)
        sound = location_sound(index, shot, media[source])
        if sound:
            filters.append(sound)
            buses["ambience"].append(f"[a{index}]")
    filters.append(
        "".join(video) + f"concat=n={len(video)}:v=1:a=0,settb=1/{FPS},setpts=N[v]"
    )
    for track in plan["tracks"]:
        index = next(indices)
        source = track["source"]
        cmd.extend([*SAFE_INPUT, "-i", str(paths[source])])
        filters.append(
            audio_filter(
                index,
                samples(track["start"]),
                samples(track["source_at"]),
                cue_length(track, media[source]["audio"]),
                track["gain"],
                samples(track["fade_in"]),
                samples(track["fade_out"]),
            )
        )
        buses[track["bus"]].append(f"[a{index}]")
    mixdown(filters, buses, length, plan["stems"])
    cmd.extend(
        [
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-r",
            str(FPS),
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-movflags",
            "+faststart",
        ]
    )
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        movie = Path(temp) / "movie.mp4"
        cmd.append(str(movie))
        audio_dir = Path(temp) / "audio"
        if plan["stems"]:
            audio_dir.mkdir()
            for name, codec in WAV_CODECS.items():
                cmd.extend(
                    [
                        "-map",
                        f"[{name}_wav]",
                        "-c:a",
                        codec,
                        str(audio_dir / f"{name}.wav"),
                    ]
                )
        execute(cmd)
        verify_movie(movie, plan, width, height)
        if plan["stems"]:
            verify_audio(audio_dir, length)
        os.link(movie, output)
        if plan["stems"]:
            try:
                audio_dir.rename(output.parent / "audio")
            except OSError:
                output.unlink()
                raise
    result = {
        "output": str(output),
        "seconds": plan["seconds"],
        "width": width,
        "height": height,
        "fps": FPS,
        "frames": plan["frames"],
    }
    if plan["stems"]:
        result["audio"] = str(output.parent / "audio")
    return result
