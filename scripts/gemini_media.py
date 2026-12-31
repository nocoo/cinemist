#!/usr/bin/env python3.11
"""Zero-dependency standalone Gemini API media generator (Nano Banana 3, Gemini 3.8 TTS, Lyria 4)."""

from __future__ import annotations

import argparse
import base64
import http.client
import io
import json
import mimetypes
import os
import re
import sys
import wave
from pathlib import Path

DEFAULTS = {
    "image": "gemini-nano-banana-3",
    "speech": "gemini-3.8-flash-tts",
    "music": "lyria-4",
}


def api_key() -> str:
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key or not re.fullmatch(r"[!-~]+", key):
        raise SystemExit("Set GEMINI_API_KEY in the environment.")
    return key


def post_generate_content(model: str, payload: dict, key: str) -> dict:
    conn = http.client.HTTPSConnection("generativelanguage.googleapis.com", timeout=360)
    try:
        conn.request(
            "POST",
            f"/v1beta/models/{model}:generateContent",
            json.dumps(payload),
            {"Content-Type": "application/json", "x-goog-api-key": key},
        )
        resp = conn.getresponse()
        body = resp.read().decode("utf-8", errors="replace")
        if resp.status != 200:
            raise SystemExit(f"Gemini HTTP {resp.status}: check model access, quota, and parameters.")
        return json.loads(body)
    finally:
        conn.close()


def wrap_pcm_wav(raw: bytes, params: list[str]) -> bytes:
    if raw.startswith(b"RIFF"):
        return raw
    opts = dict(item.split("=", 1) for item in params if "=" in item)
    rate = int(opts.get("rate", 24000))
    channels = int(opts.get("channels", 1))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((channels, 2, rate, 0, "NONE", "NONE"))
        out.writeframes(raw)
    return buf.getvalue()


def main() -> None:
    ap = argparse.ArgumentParser(description="Standalone Gemini API media helper (image, speech, music)")
    ap.add_argument("kind", choices=["image", "speech", "music"])
    ap.add_argument("prompt", help="Prompt or spoken text")
    ap.add_argument("-o", "--output", type=Path, required=True)
    ap.add_argument("--model", default=None)
    ap.add_argument("--aspect", default="16:9")
    ap.add_argument("--image", action="append", default=[], help="Reference image path(s)")
    ap.add_argument("--voice", default="Kore")
    ap.add_argument("--style", default=None)
    ap.add_argument("--check", action="store_true", help="Validate arguments and GEMINI_API_KEY offline")
    args = ap.parse_args()

    model = args.model or DEFAULTS[args.kind]
    if args.check:
        api_key()
        print(json.dumps({"kind": args.kind, "model": model, "output": str(args.output), "ready": True}))
        return

    key = api_key()
    out_path = args.output.resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if args.kind == "image":
        parts = []
        for ref in args.image:
            rp = Path(ref).resolve()
            mime = mimetypes.guess_type(rp.name)[0] or "image/jpeg"
            parts.append({"inlineData": {"mimeType": mime, "data": base64.b64encode(rp.read_bytes()).decode("ascii")}})
        parts.append({"text": args.prompt})
        payload = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "responseModalities": ["IMAGE"],
                "imageConfig": {"aspectRatio": args.aspect},
            },
        }
        reply = post_generate_content(model, payload, key)
        for cand in reply.get("candidates", []):
            for part in cand.get("content", {}).get("parts", []):
                inline = part.get("inlineData")
                if inline and inline.get("data"):
                    raw = base64.b64decode(inline["data"])
                    out_path.write_bytes(raw)
                    print(json.dumps({"model": model, "output": str(out_path), "bytes": len(raw)}))
                    return
        raise SystemExit("Gemini returned no image payload.")

    if args.kind == "speech":
        part = {"text": args.prompt}
        if args.style:
            part["speech_metadata"] = {"style": args.style}
        payload = {
            "contents": [{"role": "user", "parts": [part]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"voice": args.voice}},
            },
        }
    else:
        payload = {"contents": [{"parts": [{"text": args.prompt}]}]}
        if out_path.suffix.lower() == ".wav":
            payload["generationConfig"] = {"responseFormat": {"audio": {"mimeType": "AUDIO_WAV"}}}

    reply = post_generate_content(model, payload, key)
    cand = reply["candidates"][0]
    audio_part = next(p["inlineData"] for p in cand["content"]["parts"] if "inlineData" in p)
    raw = base64.b64decode(audio_part["data"])
    mime, *params = audio_part["mimeType"].lower().replace(" ", "").split(";")
    if out_path.suffix.lower() == ".wav" and mime in ("audio/l16", "audio/pcm", "audio/x-pcm"):
        raw = wrap_pcm_wav(raw, params)
    out_path.write_bytes(raw)
    print(json.dumps({"model": model, "output": str(out_path), "bytes": len(raw)}))


if __name__ == "__main__":
    main()
