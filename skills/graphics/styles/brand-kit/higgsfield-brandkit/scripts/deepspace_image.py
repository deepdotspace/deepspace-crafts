#!/usr/bin/env python3
"""Generate or edit one image through DeepSpace and save it locally.

Every call runs through the DeepSpace CLI (`deepspace integrations invoke`),
billed to the user's DeepSpace account at the provider's cost. No provider keys.

Routing: text-only prompts use the model's own endpoint; prompts with --image
references use fal's edit variant of the same model.

    nano-banana-3  text-only  -> gemini/generate-image (gemini-nano-banana-3)
                   with refs  -> fal/run-model google/nano-banana-3/edit
    seedream       text-only  -> fal/run-model bytedance/seedream/v5/pro/text-to-image
                   with refs  -> fal/run-model bytedance/seedream/v5/pro/edit
    gpt-image-2    text-only  -> fal/run-model openai/gpt-image-2
                   with refs  -> fal/run-model openai/gpt-image-2/edit
    recraft-vector text-only  -> fal/run-model fal-ai/recraft/v4.1/text-to-vector (SVG;
                                 exact hex palette via --colors / --background-color)

Usage:
    python3 deepspace_image.py --aspect-ratio 16:9 --resolution 4K \\
        --image ./face-1.png --output thumb.png < prompt.txt
Prints one JSON line: {"output": "<path>", "cost_usd": <float>}
"""

import argparse
import base64
import io
import json
import mimetypes
import shutil
import subprocess
import sys
import time
from pathlib import Path

FAL_HOLD_USD = 2          # fal hold per run; the run is charged fal's actual cost
POLL_SECONDS = 6
POLL_LIMIT_SECONDS = 600
RETRY_BACKOFF = (15, 30, 60, 90)
REFUSED = ("429", "Rate limit")    # the platform refused the call, so nothing was charged
TRANSIENT = REFUSED + ("503", "504", "timed out", "fetch failed")
REF_MAX_BYTES = 3 * 1024 * 1024   # larger references are downscaled to keep the request small
REF_MAX_DIM = 2048
IMAGE_TIMEOUT_MS = 600000         # synchronous image calls can outlast the CLI's 120 s default
SEEDREAM_AREA = {"1K": 1024 * 1024, "2K": 2048 * 2048, "4K": 2048 * 2048}  # fal caps Seedream 5 Pro near 4.6 MP
OPENAI_SIZE_BY_RATIO = {
    "1:1": "1024x1024", "16:9": "1536x1024", "4:3": "1536x1024", "3:2": "1536x1024",
    "9:16": "1024x1536", "3:4": "1024x1536", "2:3": "1024x1536", "4:5": "1024x1536",
}


def cli() -> list[str]:
    exe = shutil.which("deepspace")
    if exe:
        return [exe]
    sys.exit("DeepSpace CLI not found. Run: npm install -g deepspace && deepspace auth login")


def invoke(target: str, body: dict, retry_on: tuple = REFUSED, timeout_ms: int = 120000) -> dict:
    """Paid calls retry only on a 429 refusal: a timed-out paid call may already be
    billed, so it is reported, not resubmitted. Free status polls pass TRANSIENT."""
    for attempt in range(len(RETRY_BACKOFF) + 1):
        r = subprocess.run(cli() + ["integrations", "invoke", target, "-f", "-", "--json", "-y",
                                    "--timeout", str(timeout_ms)],
                           input=json.dumps(body), capture_output=True, text=True)
        try:
            res = json.loads(r.stdout)
        except json.JSONDecodeError:
            res = {"ok": False, "error": (r.stdout + r.stderr).strip()[-600:]}
        if res.get("ok"):
            return res["data"]
        err = str(res.get("error", ""))
        if not any(s in err for s in retry_on) or attempt == len(RETRY_BACKOFF):
            sys.exit(f"{target} failed: {err[:600]}")
        print(f"{target} busy; retrying in {RETRY_BACKOFF[attempt]}s", file=sys.stderr)
        time.sleep(RETRY_BACKOFF[attempt])


def as_url(ref: str) -> str:
    """Pass http(s) URLs through; inline local files as data URIs (downscaled when large)."""
    if ref.startswith(("http://", "https://", "data:")):
        return ref
    path = Path(ref).expanduser()
    if not path.is_file():
        sys.exit(f"Reference image not found: {path}")
    data, mime = path.read_bytes(), mimetypes.guess_type(path.name)[0] or "image/png"
    if len(data) > REF_MAX_BYTES:
        try:
            from PIL import Image
        except ImportError:
            sys.exit(f"{path.name} is over 3 MB; install Pillow (pip install Pillow) so it can be downscaled.")
        with Image.open(path) as im:
            im.thumbnail((REF_MAX_DIM, REF_MAX_DIM))
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=90)
        data, mime = buf.getvalue(), "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


def run_fal(model_id: str, inp: dict) -> tuple[str, float]:
    job = invoke("fal/run-model", {"model_id": model_id, "input": inp, "maxCostUsd": FAL_HOLD_USD})
    deadline = time.time() + POLL_LIMIT_SECONDS
    while True:
        if time.time() > deadline:
            sys.exit(f"fal job {job['jobId']} did not finish within {POLL_LIMIT_SECONDS}s; not resubmitted "
                     "(check it later with fal/get-result).")
        time.sleep(POLL_SECONDS)
        d = invoke("fal/get-result", {"request_id": job["jobId"]}, retry_on=TRANSIENT)
        out = d.get("output") or d.get("result")
        if str(d.get("status", "")).upper() == "COMPLETED" or out:
            images = (out or {}).get("images") or []
            if not images:
                sys.exit(f"fal returned no image: {json.dumps(d)[:600]}")
            return images[0]["url"], float(d.get("cost") or d.get("costUsd") or 0)
        if str(d.get("status", "")).upper() in ("FAILED", "ERROR", "CANCELLED"):
            sys.exit(f"fal run failed: {json.dumps(d)[:600]}")


def rgb(hex_color: str) -> dict:
    h = hex_color.lstrip("#")
    return {"r": int(h[0:2], 16), "g": int(h[2:4], 16), "b": int(h[4:6], 16)}


def seedream_size(ratio: str | None, resolution: str):
    """fal's preset for the input's own ratio, else explicit pixels for the requested ratio."""
    if not ratio:
        return "auto_1K" if resolution == "1K" else "auto_2K"
    w, h = (float(x) for x in ratio.split(":"))
    height = (SEEDREAM_AREA[resolution] * h / w) ** 0.5
    return {"width": int(height * w / h) // 16 * 16, "height": int(height) // 16 * 16}


def generate(args, prompt: str) -> tuple[str, float]:
    refs = [as_url(r) for r in args.image]
    if args.model == "seedream":
        inp = {"prompt": prompt, "image_size": seedream_size(args.aspect_ratio, args.resolution),
               "num_images": 1, "output_format": "png"}
        if refs:
            inp["image_urls"] = refs
            return run_fal("bytedance/seedream/v5/pro/edit", inp)
        return run_fal("bytedance/seedream/v5/pro/text-to-image", inp)
    if args.model == "recraft-vector":
        inp = {"prompt": prompt, "image_size": "square_hd", "colors": [rgb(c) for c in args.colors]}
        if args.background_color:
            inp["background_color"] = rgb(args.background_color)
        return run_fal("fal-ai/recraft/v4.1/text-to-vector", inp)
    if args.model == "nano-banana-3":
        if refs:
            inp = {"prompt": prompt, "image_urls": refs, "resolution": args.resolution,
                   "num_images": 1, "output_format": "png"}
            if args.aspect_ratio:
                inp["aspect_ratio"] = args.aspect_ratio
            return run_fal("google/nano-banana-3/edit", inp)
        body = {"prompt": prompt, "model": "gemini-nano-banana-3", "imageSize": args.resolution}
        if args.aspect_ratio:
            body["aspectRatio"] = args.aspect_ratio
        d = invoke("gemini/generate-image", body, timeout_ms=IMAGE_TIMEOUT_MS)
        if not d.get("base64Images"):
            sys.exit(f"No image returned (likely a content refusal): {str(d.get('text'))[:400]}")
        return d["base64Images"][0], float(d.get("costUsd") or 0)
    w, h = (int(x) for x in OPENAI_SIZE_BY_RATIO.get(args.aspect_ratio or "1:1", "1024x1024").split("x"))
    inp = {"prompt": prompt, "image_size": {"width": w, "height": h},
           "quality": args.quality, "output_format": "png"}
    if refs:
        inp["image_urls"] = refs
        return run_fal("openai/gpt-image-2/edit", inp)
    return run_fal("openai/gpt-image-2", inp)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--prompt", help="Prompt text. Omit to read it from stdin.")
    p.add_argument("--model", default="nano-banana-3", choices=["nano-banana-3", "seedream", "gpt-image-2", "recraft-vector"])
    p.add_argument("--image", action="append", default=[], metavar="PATH_OR_URL",
                   help="Reference image, repeatable, in the order the prompt names them.")
    p.add_argument("--aspect-ratio", help="e.g. 16:9, 9:16, 4:5, 1:1")
    p.add_argument("--resolution", default="2K", choices=["1K", "2K", "4K"], help="nano-banana-3 and seedream")
    p.add_argument("--quality", default="high", choices=["low", "medium", "high"], help="gpt-image-2 only")
    p.add_argument("--colors", nargs="+", default=[], metavar="HEX", help="recraft-vector only: exact logo colors")
    p.add_argument("--background-color", metavar="HEX", help="recraft-vector only")
    p.add_argument("--output", required=True)
    args = p.parse_args()
    prompt = args.prompt if args.prompt is not None else sys.stdin.read()
    if not prompt.strip():
        sys.exit("Empty prompt.")
    ref, cost = generate(args, prompt.strip())
    data = base64.b64decode(ref.split(",", 1)[1]) if ref.startswith("data:") else subprocess.run(["curl", "-fsSL", "--max-time", "120", ref], capture_output=True, check=True).stdout
    out = Path(args.output).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(json.dumps({"output": str(out.resolve()), "cost_usd": cost}))


if __name__ == "__main__":
    main()
