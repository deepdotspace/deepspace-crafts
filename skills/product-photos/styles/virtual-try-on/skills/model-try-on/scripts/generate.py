#!/usr/bin/env python3
"""Minimal image client that runs every call through DeepSpace.

Needs only the DeepSpace CLI, logged in once:
  npm install -g deepspace && deepspace auth login
Usage is billed to your DeepSpace account at the provider's cost; no API keys.

Models (--model):
  flare     -> GPT Image 2.5 Flare (default): new scenes, poses, quick variations
  sunburst  -> GPT Image 2.5 Sunburst: logos, labels and small text must survive exactly
  nano-banana-3, gpt-image-2 are also accepted.
Every GPT Image call runs on fal: openai/gpt-image-2.5/<tier>/text-to-image for
text-only prompts, openai/gpt-image-2.5/<tier>/edit with --image references
(gpt-image-2: openai/gpt-image-2 and openai/gpt-image-2/edit).

Examples:
  # text-to-image concept
  python scripts/generate.py --prompt "..." --size 1024x1024 --out out/main.png
  # on-model photo from a flat-lay garment photo
  python scripts/generate.py --image garment.jpg --size 1024x1536 --prompt-file prompt.txt --out out/try-on.png

Standard library only (plus the deepspace CLI on PATH, or npx).
"""
import argparse, base64, json, math, mimetypes, os, shutil, subprocess, sys, time

TIERS = ("flare", "sunburst")
FAL_HOLD_USD = 2          # fal hold per run; the run is charged fal's actual cost
RETRY_BACKOFF = (15, 30, 60, 90)
POLL_LIMIT_SECONDS = 600
REFUSED = ("429", "Rate limit")   # refused by the platform, so nothing was charged
TRANSIENT = REFUSED + ("503", "504", "timed out", "fetch failed")
SYNC_IMAGE_TIMEOUT_MS = 600_000   # gemini/generate-image returns only when the image is done; the CLI default is 120 s
NANO_RATIOS = ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"]


def _invoke(target, body, retry_on=REFUSED, timeout_ms=0):
    """Paid calls retry only on a 429 refusal (a timed-out paid call may already be
    billed); the free fal/get-result poll passes TRANSIENT."""
    if not shutil.which("deepspace"):
        sys.exit("DeepSpace CLI not found. Run: npm install -g deepspace && deepspace auth login")
    cli = [shutil.which("deepspace")]
    for attempt in range(len(RETRY_BACKOFF) + 1):
        r = subprocess.run(cli + ["integrations", "invoke", target, "-f", "-", "--json", "-y"]
                           + (["--timeout", str(timeout_ms)] if timeout_ms else []),
                           input=json.dumps(body), capture_output=True, text=True)
        try:
            res = json.loads(r.stdout)
        except json.JSONDecodeError:
            res = {"ok": False, "error": (r.stdout + r.stderr).strip()[-500:]}
        if res.get("ok"):
            return res["data"]
        err = str(res.get("error", ""))
        if not any(s in err for s in retry_on) or attempt == len(RETRY_BACKOFF):
            sys.exit(f"{target} failed: {err[:500]}\n(Not logged in? Run: deepspace auth login)")
        print(f"{target} busy; retrying in {RETRY_BACKOFF[attempt]}s", file=sys.stderr)
        time.sleep(RETRY_BACKOFF[attempt])


def _data_url(path):
    mime = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode()}"


def _fal(model_id, inp):
    job = _invoke("fal/run-model", {"model_id": model_id, "input": inp, "maxCostUsd": FAL_HOLD_USD})
    deadline = time.time() + POLL_LIMIT_SECONDS
    while True:
        if time.time() > deadline:
            sys.exit(f"fal job {job['jobId']} did not finish within {POLL_LIMIT_SECONDS}s; not resubmitted.")
        time.sleep(6)
        d = _invoke("fal/get-result", {"request_id": job["jobId"]}, retry_on=TRANSIENT)
        out = d.get("output") or d.get("result")
        status = str(d.get("status", "")).upper()
        if status == "COMPLETED" or out:
            return [img["url"] for img in (out or {}).get("images", [])]
        if status in ("FAILED", "ERROR", "CANCELLED"):
            sys.exit(f"fal run failed: {json.dumps(d)[:500]}")


def _wh(size):
    w, h = (int(x) for x in size.lower().split("x"))
    return {"width": w, "height": h}


def _nano_shape(size):
    """Map a WxH size to Nano Banana 3's nearest aspect ratio and resolution tier."""
    w, h = (int(x) for x in size.lower().split("x"))
    ratio = min(NANO_RATIOS, key=lambda r: abs(math.log((w / h) / (int(r.split(":")[0]) / int(r.split(":")[1])))))
    return ratio, ("1K" if max(w, h) <= 1536 else "2K" if max(w, h) <= 2560 else "4K")


def generate(prompt, model="flare", size="1024x1024", images=None, n=1, quality=None):
    if model in TIERS or model == "gpt-image-2":
        inp = {"prompt": prompt, "image_size": _wh(size), "num_images": n, "output_format": "png"}
        if quality:
            inp["quality"] = quality
        base = f"openai/gpt-image-2.5/{model}" if model in TIERS else "openai/gpt-image-2"
        if images:
            inp["image_urls"] = [_data_url(p) for p in images]
            return _fal(f"{base}/edit", inp)
        return _fal(f"{base}/text-to-image" if model in TIERS else base, inp)
    if model == "nano-banana-3":
        ratio, res = _nano_shape(size)
        if images:
            return _fal("google/nano-banana-3/edit", {"prompt": prompt, "image_urls": [_data_url(p) for p in images],
                                                      "aspect_ratio": ratio, "resolution": res,
                                                      "num_images": n, "output_format": "png"})
        return [_invoke("gemini/generate-image", {"prompt": prompt, "model": "gemini-nano-banana-3",
                                                  "aspectRatio": ratio, "imageSize": res},
                        timeout_ms=SYNC_IMAGE_TIMEOUT_MS)["base64Images"][0]
                for _ in range(n)]
    sys.exit(f"Unknown model {model}: use flare, sunburst, nano-banana-3 or gpt-image-2")


def _bytes(ref):
    if ref.startswith("data:"):
        return base64.b64decode(ref.split(",", 1)[1])
    return subprocess.run(["curl", "-fsSL", "--max-time", "120", ref], capture_output=True, check=True).stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prompt", help="prompt text (or use --prompt-file)")
    ap.add_argument("--prompt-file")
    ap.add_argument("--model", default="flare", help="flare | sunburst | nano-banana-3 | gpt-image-2 (default flare)")
    ap.add_argument("--size", default="1024x1024", help="1024x1024 | 1024x1536 | 1536x1024 | 2048x2048 ...")
    ap.add_argument("--image", action="append", help="reference image(s); switches to the edit endpoint")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--quality", choices=["low", "medium", "high", "auto"], help="flare, sunburst and gpt-image-2")
    ap.add_argument("--out", default="out/image.png")
    a = ap.parse_args()
    prompt = a.prompt or (open(a.prompt_file, encoding="utf-8").read() if a.prompt_file else None)
    if not prompt:
        ap.error("--prompt or --prompt-file is required")
    refs = generate(prompt, a.model, a.size, a.image, a.n, a.quality)
    if not refs:
        sys.exit("No image returned (possibly a content refusal); rephrase the prompt.")
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    root, ext = os.path.splitext(a.out)
    for i, ref in enumerate(refs):
        path = a.out if i == 0 else f"{root}-{i+1}{ext or '.png'}"
        with open(path, "wb") as f:
            f.write(_bytes(ref))
        print(path)


if __name__ == "__main__":
    main()
