#!/usr/bin/env python3
"""deepspace_media.py — generate the paid inputs for compose.py through DeepSpace.

Every call runs the DeepSpace CLI (`deepspace integrations invoke ... --json -y`), so the
user needs only a DeepSpace account (`npm install -g deepspace && deepspace auth login`);
usage is billed to that account at the provider's cost. No fal or ElevenLabs keys.

  deepspace_media.py image --prompt "..." --out keyframes/scene-01.png [--aspect 9:16] [--resolution 2K] [--ref anchor.png ...]
  deepspace_media.py video --image keyframes/scene-01.png --prompt "..." --duration 5 --out clips/clip-01.mp4
  deepspace_media.py vo    --text "..." --out audio/vo-01.mp3 [--voice <elevenlabs voice id>]
  deepspace_media.py music --prompt "..." --seconds 30 --out audio/music.mp3

`--image` / `--ref` take a local file (sent as a data URI) or an https URL.
Each command prints one JSON line: {"out": ..., "url": ..., "cost_usd": ...} (cost_usd is null when the
provider does not report it; DeepSpace still bills the provider's actual cost).
"""
import argparse, base64, json, mimetypes, os, subprocess, sys, time

IMAGE_MODEL = "google/nano-banana-3"             # text-to-image keyframes and cast anchors
IMAGE_EDIT_MODEL = "fal-ai/nano-banana-pro/edit"  # keyframes that must match a cast anchor
VIDEO_MODEL = "fal-ai/kling-video/v3/pro/image-to-video"
MUSIC_MODEL = "fal-ai/stable-audio-25/text-to-audio"


def call(target, body):
    # The body goes in on stdin (-f -) so a local image sent as a data URI fits.
    r = subprocess.run(["deepspace", "integrations", "invoke", target, "--json", "-y", "-f", "-"],
                       input=json.dumps(body), capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        # Not JSON (the CLI crashed or timed out): report it as a failed call; callers decide what that means.
        return {"ok": False, "error": f"{target} gave no JSON: {r.stdout[-800:]} {r.stderr[-800:]}"}


def run_fal(model, inp, hold, timeout_min=5):
    """Start a fal run, poll until COMPLETED, return the result data.

    The submit is retried only when the platform refused it for rate limiting (429), never
    after a timeout or network error, because the first job may already be running and paid.
    Polling stops at FAILED, ERROR or CANCELLED, or after timeout_min minutes. A failed or
    unreadable poll (a passing network or fal error) counts as still pending until then."""
    for attempt in range(20):
        job = call("fal/run-model", {"model_id": model, "input": inp, "maxCostUsd": hold})
        if job.get("ok"):
            break
        if "429" not in json.dumps(job):
            sys.exit(json.dumps(job)[:1500])
        time.sleep(min(60, 10 * (attempt + 1)))
    else:
        sys.exit("fal kept rate limiting; try again later")
    job_id = job["data"]["jobId"]
    print(f"fal job {job_id} ({model})", file=sys.stderr)
    deadline = time.time() + timeout_min * 60
    last_error = ""
    while time.time() < deadline:
        time.sleep(6)
        r = call("fal/get-result", {"request_id": job_id})
        if not r.get("ok", True):
            last_error = json.dumps(r)[:600]
            continue
        d = r.get("data") or {}
        if d.get("status") == "COMPLETED":
            return d
        if d.get("status") in ("FAILED", "ERROR", "CANCELLED"):
            sys.exit(json.dumps(r)[:1500])
    sys.exit(f"fal job {job_id} not finished after {timeout_min} min{' (last poll error: ' + last_error + ')' if last_error else ''}; "
             f"it may still be running, so do not resubmit. Check it later with fal/get-result instead of starting a new (paid) run")


def as_url(path_or_url):
    if path_or_url.startswith(("http://", "https://", "data:")):
        return path_or_url
    mime = mimetypes.guess_type(path_or_url)[0] or "image/png"
    with open(path_or_url, "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode()}"


def save(url, out):
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    if url.startswith("data:"):
        with open(out, "wb") as f:
            f.write(base64.b64decode(url.split(",", 1)[1]))
    else:
        subprocess.run(["curl", "-sSfL", "-o", out, url], check=True)


def output_of(d):
    return d.get("output") or d.get("result") or {}


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    im = sub.add_parser("image")
    im.add_argument("--prompt", required=True)
    im.add_argument("--out", required=True)
    im.add_argument("--aspect", default="9:16")
    im.add_argument("--resolution", default="2K")
    im.add_argument("--ref", action="append", default=[], help="cast anchor or style reference (repeatable)")
    vi = sub.add_parser("video")
    vi.add_argument("--image", required=True)
    vi.add_argument("--prompt", required=True)
    vi.add_argument("--duration", default="5", help="seconds, 3-15")
    vi.add_argument("--model", default=VIDEO_MODEL)
    vi.add_argument("--out", required=True)
    vo = sub.add_parser("vo")
    vo.add_argument("--text", required=True)
    vo.add_argument("--voice", default=None)
    vo.add_argument("--model", default="eleven_v4_turbo")
    vo.add_argument("--out", required=True)
    mu = sub.add_parser("music")
    mu.add_argument("--prompt", required=True)
    mu.add_argument("--seconds", type=int, default=30)
    mu.add_argument("--out", required=True)
    a = ap.parse_args()

    if a.cmd == "image":
        inp = {"prompt": a.prompt, "aspect_ratio": a.aspect, "resolution": a.resolution,
               "num_images": 1, "output_format": "png"}
        if a.ref:
            d = run_fal(IMAGE_EDIT_MODEL, dict(inp, image_urls=[as_url(r) for r in a.ref]), 2)
        else:
            d = run_fal(IMAGE_MODEL, inp, 2)
        url = output_of(d)["images"][0]["url"]
    elif a.cmd == "video":
        # generate_audio stays false: the real narration is muxed by compose.py, and a
        # model-invented dialog track would fight it.
        inp = {"prompt": a.prompt, "duration": str(a.duration), "generate_audio": False}
        if "kling" in a.model:
            inp["start_image_url"] = as_url(a.image)
        else:
            inp.update(image_url=as_url(a.image), resolution="720p")
        d = run_fal(a.model, inp, 0.2 * int(a.duration) + 1, timeout_min=20)
        url = output_of(d)["video"]["url"]
    elif a.cmd == "music":
        d = run_fal(MUSIC_MODEL, {"prompt": a.prompt, "seconds_total": a.seconds}, 2)
        out = output_of(d)
        url = (out.get("audio") or out.get("audio_file") or {}).get("url")
    else:
        body = {"text": a.text, "model_id": a.model}
        if a.voice:
            body["voice_id"] = a.voice
        r = call("elevenlabs/generate-speech", body)
        if not r.get("ok"):
            sys.exit(json.dumps(r)[:1500])
        url, d = r["data"]["audioUrl"], {}
    save(url, a.out)
    # Some fal models report their cost (e.g. nano-banana-3 in output.usage); others bill their listed unit price.
    cost = d.get("costUsd") or (output_of(d).get("usage") or {}).get("cost")
    print(json.dumps({"out": a.out, "url": url if not url.startswith("data:") else "data-uri", "cost_usd": cost}))


if __name__ == "__main__":
    main()
