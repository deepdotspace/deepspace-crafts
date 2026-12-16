#!/usr/bin/env python3
"""Generate Dramake stills, shots, and voice lines through the DeepSpace CLI.

Every paid call goes through `deepspace integrations invoke`, so no provider keys
are needed. Bodies are written to a temp file and passed with `-f`. Polling is
bounded, and a paid submit is retried only when the platform refuses it with a
rate limit; a timeout prints the request id for `result` recovery instead.

  deepspace_media.py image  --prompt-file p.txt [--ref sheet.jpg ...] --out a.jpg
  deepspace_media.py video  --image start.jpg --prompt-file p.txt --duration 5 --out b.mp4
  deepspace_media.py speech --text "Line." --voice VOICE_ID --out c.mp3
  deepspace_media.py music  --prompt "Tense strings, no vocals" --duration 40 --out bed.mp3
  deepspace_media.py transcribe final.wav             # ASR check before acceptance
  deepspace_media.py result REQUEST_ID --out b.mp4   # recover a job, never resubmit

Add --dry-run to print the exact request without paying.
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

IMAGE_MODEL = "google/nano-banana-3"
IMAGE_EDIT_MODEL = "google/nano-banana-3/edit"
VIDEO_MODEL = "bytedance/seedance-2.0/mini/image-to-video"
SPEECH_MODEL = "eleven_v4_turbo"
SPEECH_RATE = 0.000052  # USD per character, paid tier; billed per character, no cost field returned
DOUBLE_RATE_SPEECH = {"eleven_v4", "eleven_multilingual_v2", "eleven_v3"}
MUSIC_MODEL = "cassetteai/music-generator"
TRANSCRIBE_MODEL = "fal-ai/elevenlabs/speech-to-text/scribe-v2"
POLL_SECONDS = 6
POLL_LIMIT = {"image": 5 * 60, "music": 5 * 60, "video": 20 * 60}
FINAL_FAILURES = {"FAILED", "ERROR", "CANCELLED"}


def cli() -> list[str]:
    exe = os.environ.get("DEEPSPACE_CLI") or shutil.which("deepspace")
    if not exe:
        raise SystemExit("deepspace CLI not found: npm install -g deepspace && deepspace auth login")
    return [exe]


def invoke(target: str, body: dict) -> dict:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
        json.dump(body, handle)
        body_path = handle.name
    try:
        proc = subprocess.run(
            cli() + ["integrations", "invoke", target, "--json", "-y", "-f", body_path],
            capture_output=True, text=True,
        )
    finally:
        os.unlink(body_path)
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "error": (proc.stdout + proc.stderr).strip()[-1500:]}


def is_rate_limited(response: dict) -> bool:
    text = json.dumps(response).lower()
    return "429" in text or "rate limit" in text or "too many requests" in text


def as_url(value: str) -> str:
    """Pass URLs through; turn a local file into a data URL fal accepts."""
    if value.startswith(("http://", "https://", "data:")):
        return value
    path = Path(value)
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def submit(model: str, model_input: dict, max_cost: float) -> str:
    body = {"model_id": model, "input": model_input, "maxCostUsd": max_cost}
    for attempt in range(5):
        response = invoke("fal/run-model", body)
        job_id = (response.get("data") or {}).get("jobId")
        if response.get("ok") and job_id:
            return job_id
        if not is_rate_limited(response):
            raise SystemExit("submit refused, not retrying: " + json.dumps(response)[:1500])
        wait = 20 * (attempt + 1)
        print(f"rate limited, retrying in {wait}s", file=sys.stderr)
        time.sleep(wait)
    raise SystemExit("still rate limited after 5 attempts; nothing was charged")


def poll(request_id: str, limit_seconds: int) -> dict:
    deadline = time.time() + limit_seconds
    while time.time() < deadline:
        time.sleep(POLL_SECONDS)
        response = invoke("fal/get-result", {"request_id": request_id})
        data = response.get("data") or {}
        status = str(data.get("status", "")).upper()
        if status == "COMPLETED":
            return data
        if status in FINAL_FAILURES:
            raise SystemExit(f"job {request_id} ended {status}: " + json.dumps(response)[:1500])
    raise SystemExit(
        f"job {request_id} still running after {limit_seconds}s. Status is unknown, so do not "
        f"resubmit; recover it with: deepspace_media.py result {request_id} --out <file>"
    )


def media_url(data: dict) -> str:
    output = data.get("output") or data.get("result") or {}
    if output.get("video"):
        return output["video"]["url"]
    if output.get("images"):
        return output["images"][0]["url"]
    for key in ("audio_file", "audio"):
        if isinstance(output.get(key), dict):
            return output[key]["url"]
    raise SystemExit("no media in output: " + json.dumps(output)[:800])


def cost_of(data: dict):
    for key in ("costUsd", "cost_usd", "cost"):
        if data.get(key) is not None:
            return data[key]
    return None


def save(url: str, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["curl", "-sSfL", "-o", str(out), url], check=True)


def settle_cost(request_id: str, data: dict):
    """costUsd settles a few seconds after COMPLETED and is not repeated on later polls."""
    for _ in range(4):
        if cost_of(data) is not None:
            return cost_of(data)
        time.sleep(5)
        data = invoke("fal/get-result", {"request_id": request_id}).get("data") or {}
    return None


def finish(kind: str, model: str, request_id: str, data: dict, out: Path) -> None:
    url = media_url(data)
    save(url, out)
    data = {**data, "costUsd": settle_cost(request_id, data)}
    print(json.dumps({"kind": kind, "model": model, "request_id": request_id,
                      "out": str(out), "url": url, "cost_usd": cost_of(data)}))


def read_text(inline: str | None, file: str | None) -> str:
    if file:
        return Path(file).read_text(encoding="utf-8").strip()
    if inline:
        return inline
    raise SystemExit("give --prompt/--text or a file")


def run_image(args) -> None:
    prompt = read_text(args.prompt, args.prompt_file)
    model = IMAGE_EDIT_MODEL if args.ref else IMAGE_MODEL
    model_input = {"prompt": prompt, "aspect_ratio": args.aspect, "resolution": args.resolution,
                   "output_format": "jpeg", "num_images": 1}
    if args.ref:
        model_input["image_urls"] = [as_url(ref) for ref in args.ref]
    run_fal("image", model, model_input, args)


def run_video(args) -> None:
    if args.resolution == "1080p" and "/mini/" in args.model:
        raise SystemExit("Seedance 2.0 mini takes 480p or 720p; pass --model with a model that takes 1080p")
    model_input = {"prompt": read_text(args.prompt, args.prompt_file), "image_url": as_url(args.image),
                   "duration": str(args.duration), "resolution": args.resolution,
                   "aspect_ratio": args.aspect, "generate_audio": args.audio}
    if args.end_image:
        model_input["end_image_url"] = as_url(args.end_image)
    run_fal("video", args.model, model_input, args)


def run_music(args) -> None:
    model_input = {"prompt": read_text(args.prompt, args.prompt_file), "duration": args.duration}
    run_fal("music", MUSIC_MODEL, model_input, args)


def run_fal(kind: str, model: str, model_input: dict, args) -> None:
    if args.dry_run:
        shown = {k: (v[:60] + "..." if isinstance(v, str) and v.startswith("data:") else v)
                 for k, v in model_input.items()}
        print(json.dumps({"target": "fal/run-model", "model_id": model, "input": shown,
                          "maxCostUsd": args.max_cost}, indent=2))
        return
    request_id = submit(model, model_input, args.max_cost)
    print(f"submitted {model} as {request_id}", file=sys.stderr)
    finish(kind, model, request_id, poll(request_id, POLL_LIMIT[kind]), Path(args.out))


def run_speech(args) -> None:
    body = {"text": read_text(args.text, args.text_file), "voice_id": args.voice,
            "model_id": args.model, "output_format": "mp3_44100_128"}
    if args.dry_run:
        print(json.dumps({"target": "elevenlabs/generate-speech", **body}, indent=2))
        return
    response = invoke("elevenlabs/generate-speech", body)
    data = response.get("data") or {}
    audio = next((v for v in data.values() if isinstance(v, str) and v.startswith("data:")), None)
    if not audio:
        raise SystemExit("speech failed: " + json.dumps(response)[:1500])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(base64.b64decode(audio.split(",", 1)[1]))
    if data.get("warning"):
        print("warning: " + data["warning"], file=sys.stderr)
    rate = SPEECH_RATE * (2 if args.model in DOUBLE_RATE_SPEECH else 1)
    print(json.dumps({"kind": "speech", "voice": args.voice, "out": str(out),
                      "estimated_cost_usd": round(len(body["text"]) * rate, 4)}))


def run_transcribe(args) -> None:
    request_id = submit(TRANSCRIBE_MODEL, {"audio_url": as_url(args.audio), "language_code": args.language}, 2.0)
    data = poll(request_id, POLL_LIMIT["image"])
    data["costUsd"] = settle_cost(request_id, data)
    output = data.get("output") or data.get("result") or {}
    words = [w for w in output.get("words", []) if w.get("type", "word") != "spacing"]
    print(json.dumps({"kind": "transcript", "request_id": request_id, "text": output.get("text"),
                      "words": [[w.get("text"), w.get("start"), w.get("end"), w.get("speaker_id")] for w in words],
                      "cost_usd": cost_of(data)}))


def run_result(args) -> None:
    data = poll(args.request_id, POLL_LIMIT["video"])
    finish("recovered", "", args.request_id, data, Path(args.out))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    def common(p, max_cost):
        p.add_argument("--prompt")
        p.add_argument("--prompt-file")
        p.add_argument("--aspect", default="9:16")
        p.add_argument("--out", required=True)
        p.add_argument("--max-cost", type=float, default=max_cost, help="USD hold for this job")
        p.add_argument("--dry-run", action="store_true")

    image = sub.add_parser("image", help="Nano Banana 3 still; --ref switches to the edit model")
    common(image, 3.0)
    image.add_argument("--ref", action="append", help="reference image path or URL (repeatable)")
    image.add_argument("--resolution", default="2K", choices=["1K", "2K", "4K"])
    image.set_defaults(func=run_image)

    video = sub.add_parser("video", help="Seedance image-to-video shot from an approved start frame")
    common(video, 3.0)
    video.add_argument("--image", required=True, help="start frame path or URL")
    video.add_argument("--end-image")
    video.add_argument("--model", default=VIDEO_MODEL)
    video.add_argument("--duration", type=int, default=5, choices=range(4, 16))
    video.add_argument("--resolution", default="720p", choices=["480p", "720p", "1080p"],
                       help="480p or 720p for the default Seedance 2.0 mini; 1080p only with a --model that takes it")
    video.add_argument("--audio", action=argparse.BooleanOptionalAction, default=True,
                       help="native ambience/Foley (same price either way)")
    video.set_defaults(func=run_video)

    music = sub.add_parser("music", help="instrumental score bed for the post mix")
    common(music, 2.0)
    music.add_argument("--duration", type=int, default=40, help="seconds")
    music.set_defaults(func=run_music)

    speech = sub.add_parser("speech", help="ElevenLabs voice line")
    speech.add_argument("--text")
    speech.add_argument("--text-file")
    speech.add_argument("--voice", required=True)
    speech.add_argument("--model", default=SPEECH_MODEL)
    speech.add_argument("--out", required=True)
    speech.add_argument("--dry-run", action="store_true")
    speech.set_defaults(func=run_speech)

    transcribe = sub.add_parser("transcribe", help="ASR check of a line or final mix (ElevenLabs Scribe v2 on fal)")
    transcribe.add_argument("audio", help="audio file path or URL")
    transcribe.add_argument("--language", default="eng")
    transcribe.set_defaults(func=run_transcribe)

    result = sub.add_parser("result", help="recover a submitted fal job without paying again")
    result.add_argument("request_id")
    result.add_argument("--out", required=True)
    result.set_defaults(func=run_result)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
