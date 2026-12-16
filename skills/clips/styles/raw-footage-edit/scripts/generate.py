"""Optional: generate an image (Nano Banana), a video clip (Seedance), or a music bed (Lyria) through DeepSpace.
Needs the DeepSpace CLI, logged in (npm install -g deepspace && deepspace auth login). Usage is billed to the
DeepSpace account at the provider's cost; no Gemini or fal key is needed.
usage: generate.py image OUT.jpg --prompt "..." [--aspect 9:16]
       generate.py video OUT.mp4 --prompt "..." [--image START.jpg] [--seconds 6] [--aspect 9:16]
       generate.py music OUT.mp3 --prompt "driving house groove, punchy drums and bass, no lead melody" [--seconds 45]
--model overrides the default fal model. Find others with:
  deepspace integrations invoke fal/list-models --json -y -d '{"q":"seedance"}'"""
import argparse, base64, json, mimetypes, os, subprocess, sys, time

MODELS = {"image": "google/nano-banana-3", "video": "bytedance/seedance-2.0/fast/text-to-video", "music": "fal-ai/lyria3"}
IMAGE_TO_VIDEO = "bytedance/seedance-2.0/fast/image-to-video"   # used when --image gives the first frame
LONG_MUSIC = "google/lyria-3.5"   # the clip model always makes 30 seconds


def deepspace(target, body):
    """One `deepspace integrations invoke` call; returns the parsed JSON reply."""
    try:
        p = subprocess.run(["deepspace", "integrations", "invoke", target, "--json", "-y", "-f", "-"],
                           input=json.dumps(body), capture_output=True, text=True)
    except FileNotFoundError:
        sys.exit("DeepSpace CLI not found. Run: npm install -g deepspace && deepspace auth login")
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:   # e.g. a dropped connection; callers decide whether that is final
        return {"ok": False, "error": (p.stdout + p.stderr)[-600:]}


def rate_limited(reply):
    """True when the platform refused the call for rate limiting (nothing was charged)."""
    err = str(reply.get("error", "")).lower()
    return reply.get("ok") is False and ("429" in err or "rate limit" in err)


def run(model, inp, hold, limit_minutes):
    """Run a fal model through DeepSpace and wait for it. maxCostUsd is a hold; the run is charged its real cost.
    Only a rate-limit refusal is resubmitted: after any other error the job may already be running and billed."""
    for attempt in range(20):
        job = deepspace("fal/run-model", {"model_id": model, "input": inp, "maxCostUsd": hold})
        if (job.get("data") or {}).get("jobId"):
            break
        if not rate_limited(job):
            sys.exit(f"{model} failed: {json.dumps(job)[:600]}")
        time.sleep(10 + 5 * attempt)
    else:
        sys.exit(f"{model}: fal kept rate-limiting, try again in a minute")
    job_id, errors = job["data"]["jobId"], 0
    deadline = time.time() + limit_minutes * 60
    while time.time() < deadline:
        time.sleep(6)
        r = deepspace("fal/get-result", {"request_id": job_id})
        d = r.get("data") or {}
        status = str(d.get("status", "")).upper()
        if status == "COMPLETED":
            return d.get("output") or d.get("result") or {}
        if status in ("FAILED", "ERROR", "CANCELLED"):
            sys.exit(f"{model} failed: {json.dumps(r)[:600]}")
        errors = errors + 1 if r.get("ok") is False and not rate_limited(r) else 0
        if errors >= 5:
            sys.exit(f"{model}: status checks keep failing for job {job_id}: {json.dumps(r)[:600]}")
    sys.exit(f"{model}: job {job_id} not done after {limit_minutes} minutes. Don't resubmit; check it with "
             f"deepspace integrations invoke fal/get-result --json -y -d '{{\"request_id\":\"{job_id}\"}}'")


def data_url(path):
    return f"data:{mimetypes.guess_type(path)[0] or 'image/jpeg'};base64," + base64.b64encode(open(path, "rb").read()).decode()


def save(url, out):
    subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", out, url], check=True)


def image(a):
    res = run(a.model, {"prompt": a.prompt, "aspect_ratio": a.aspect, "resolution": "1K", "output_format": "jpeg", "num_images": 1}, 2, 5)
    save(res["images"][0]["url"], a.out)


def video(a):
    seconds = str(min(15, max(4, round(a.seconds or 6))))   # Seedance takes 4 to 15 seconds
    inp = {"prompt": a.prompt, "duration": seconds, "resolution": "720p", "aspect_ratio": a.aspect, "generate_audio": False}
    model = a.model
    if a.image:   # the image becomes the first frame
        inp["image_url"] = data_url(a.image)
        model = IMAGE_TO_VIDEO if model == MODELS["video"] else model
    save(run(model, inp, 3, 20)["video"]["url"], a.out)


def music(a):
    seconds = a.seconds or 30
    model = a.model if a.model != MODELS["music"] or seconds <= 30 else LONG_MUSIC
    prompt = f"{a.prompt}. Instrumental only, no vocals." + (f" About {round(seconds)} seconds long." if model == LONG_MUSIC else "")
    save(run(model, {"prompt": prompt}, 2, 10)["audio"]["url"], a.out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=MODELS)
    ap.add_argument("out")
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--image")
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--aspect", default="9:16")
    ap.add_argument("--model")
    a = ap.parse_args()
    a.model = a.model or MODELS[a.kind]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    {"image": image, "video": video, "music": music}[a.kind](a)
    print(f"{a.kind} -> {a.out}")


if __name__ == "__main__":
    main()
