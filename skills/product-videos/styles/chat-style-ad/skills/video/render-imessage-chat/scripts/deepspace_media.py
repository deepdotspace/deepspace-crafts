#!/usr/bin/env python3
"""deepspace_media.py — make the optional paid inputs of an iMessage chat ad through DeepSpace.

Every call runs the DeepSpace CLI (`deepspace integrations invoke ... --json -y`), so the
user needs only a DeepSpace account (`npm install -g deepspace && deepspace auth login`);
usage is billed to that account at the provider's cost. No fal or ElevenLabs keys.

  deepspace_media.py image --prompt "..." --out working/photo.png [--aspect 4:5] [--resolution 1K]
  deepspace_media.py music --prompt "..." --seconds 20 --out working/music-bed.mp3

`image` makes a chat photo for an `attachment` message (google/nano-banana-3).
`music` makes an instrumental bed for `render.sh --music` (fal-ai/elevenlabs/music).
Each command prints one JSON line: {"out": ..., "url": ..., "cost_usd": ...} (cost_usd is null
when the provider does not report it; DeepSpace still bills the provider's actual cost).
"""
import argparse, base64, json, os, subprocess, sys, time

IMAGE_MODEL = "google/nano-banana-3"
MUSIC_MODEL = "fal-ai/elevenlabs/music"


def call(target, body):
    # The body goes in on stdin (-f -), so user text never meets shell quoting.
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


def save(url, out):
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    if url.startswith("data:"):
        with open(out, "wb") as f:
            f.write(base64.b64decode(url.split(",", 1)[1]))
    else:
        subprocess.run(["curl", "-sSfL", "-o", out, url], check=True)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    im = sub.add_parser("image")
    im.add_argument("--prompt", required=True)
    im.add_argument("--out", required=True)
    im.add_argument("--aspect", default="4:5")
    im.add_argument("--resolution", default="1K")
    mu = sub.add_parser("music")
    mu.add_argument("--prompt", required=True)
    mu.add_argument("--seconds", type=int, default=20, help="3-600")
    mu.add_argument("--out", required=True)
    a = ap.parse_args()

    if a.cmd == "image":
        d = run_fal(IMAGE_MODEL, {"prompt": a.prompt, "aspect_ratio": a.aspect, "resolution": a.resolution,
                                  "num_images": 1, "output_format": "png"}, 2)
        out = d.get("output") or d.get("result") or {}
        url = out["images"][0]["url"]
    else:
        # The bed sits under the send/receive sounds, so it must never sing.
        d = run_fal(MUSIC_MODEL, {"prompt": a.prompt, "music_length_ms": a.seconds * 1000,
                                  "force_instrumental": True}, 2)
        out = d.get("output") or d.get("result") or {}
        url = (out.get("audio") or {}).get("url")
    save(url, a.out)
    # Some fal models report their cost (nano-banana-3 in output.usage); others bill their listed unit price.
    cost = d.get("costUsd") or (out.get("usage") or {}).get("cost")
    print(json.dumps({"out": a.out, "url": url, "cost_usd": cost}))


if __name__ == "__main__":
    main()
