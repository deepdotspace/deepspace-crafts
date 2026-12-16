#!/usr/bin/env python3
"""product-shots-image-gen — unified image-generation engine.

Every call runs through the DeepSpace CLI (`deepspace integrations invoke`),
so the only setup is a DeepSpace login (`npm install -g deepspace &&
deepspace auth login`). Usage is billed to the DeepSpace account at the
provider's cost; no fal, OpenAI or Gemini keys are needed.

Routing (one rule: text-only prompts use the model's own endpoint, prompts
with reference images use fal's edit variant of the same model):

    nano-banana-3  text-only  -> gemini/generate-image (gemini-nano-banana-3)
                   with refs  -> fal/run-model google/nano-banana-3/edit
    gpt-image-2    text-only  -> fal/run-model openai/gpt-image-2
                   with refs  -> fal/run-model openai/gpt-image-2/edit

Usage:
    # Text-to-image (default model — Nano Banana 3)
    python generate.py --prompt "a red apple on wood"

    # With aspect ratio
    python generate.py --prompt "Instagram post hero shot" --aspect-ratio 1:1

    # Image-to-image (reference image is auto-resized if > 1024px or > 1MB)
    python generate.py --prompt "change background to a beach" \\
                       --reference-image ./apple.png

    # On-image text (headlines, labels, CTAs) -> gpt-image-2
    python generate.py --prompt "poster with headline 'SALE'" --model gpt-image-2 --aspect-ratio 3:2
"""

import argparse
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image

# --- Configuration -----------------------------------------------------------

DEFAULT_MODEL = "nano-banana-3"
MODELS = {
    "nano-banana-3": {"family": "gemini", "edit": "google/nano-banana-3/edit"},
    "gpt-image-2": {"family": "openai", "text": "openai/gpt-image-2", "edit": "openai/gpt-image-2/edit"},
}

REF_MAX_DIM = 1024     # keeps the data-URI request body small
REF_MAX_BYTES = 1024 * 1024
FAL_HOLD_USD = 2       # fal hold per run; the run is charged fal's actual cost
POLL_SECONDS = 6
POLL_LIMIT_SECONDS = 600
RETRY_BACKOFF = (15, 30, 60, 90)   # seconds; fal returns 429 under load
REFUSED = ("429", "Rate limit")    # the platform refused the call, so nothing was charged
TRANSIENT = REFUSED + ("503", "504", "timed out", "fetch failed")
SYNC_IMAGE_TIMEOUT_MS = 600_000     # gemini/generate-image returns only when the image is done; the CLI default is 120 s

OPENAI_SIZE_BY_RATIO = {
    "1:1": "1024x1024",
    "3:2": "1536x1024", "4:3": "1536x1024", "16:9": "1536x1024",
    "2:3": "1024x1536", "3:4": "1024x1536", "9:16": "1024x1536",
    "4:5": "1024x1536", "5:4": "1536x1024", "21:9": "1536x1024",
}


def deepspace_cli() -> list[str]:
    exe = shutil.which("deepspace")
    if exe:
        return [exe]
    sys.exit(
        "DeepSpace CLI not found. Install and log in once:\n"
        "  npm install -g deepspace\n"
        "  deepspace auth login"
    )


def invoke(target: str, body: dict, retry_on: tuple = REFUSED, timeout_ms: int = 0) -> dict:
    """Call one DeepSpace integration endpoint. Paid calls retry only when the
    platform refused them (429); a timed-out paid call may already be billed, so
    it is reported, not resubmitted. Free status polls pass retry_on=TRANSIENT."""
    for attempt in range(len(RETRY_BACKOFF) + 1):
        r = subprocess.run(
            deepspace_cli() + ["integrations", "invoke", target, "-f", "-", "--json", "-y"]
            + (["--timeout", str(timeout_ms)] if timeout_ms else []),
            input=json.dumps(body), capture_output=True, text=True,
        )
        try:
            res = json.loads(r.stdout)
        except json.JSONDecodeError:
            res = {"ok": False, "error": (r.stdout + r.stderr).strip()[-600:]}
        if res.get("ok"):
            return res["data"]
        err = str(res.get("error", ""))
        retryable = any(s in err for s in retry_on)
        if "auth" in str(res.get("code", "")) or "login" in err.lower():
            sys.exit(f"DeepSpace auth error: {err}\n  Run: deepspace auth login")
        if not retryable or attempt == len(RETRY_BACKOFF):
            sys.exit(f"{target} failed: {err[:600]}")
        wait = RETRY_BACKOFF[attempt]
        print(f"[image-gen] {target} busy ({err[:80]}); retrying in {wait}s", file=sys.stderr)
        time.sleep(wait)


def maybe_resize(path: Path) -> Path:
    """Resize reference image if exceeds REF_MAX_DIM or REF_MAX_BYTES."""
    if path.stat().st_size <= REF_MAX_BYTES:
        with Image.open(path) as im:
            if max(im.size) <= REF_MAX_DIM:
                return path
    with Image.open(path) as im:
        im.thumbnail((REF_MAX_DIM, REF_MAX_DIM), Image.LANCZOS)
        suffix = ".jpg" if im.mode == "RGB" else path.suffix
        tmp = Path(tempfile.mktemp(prefix="ref_", suffix=suffix))
        save_kwargs = {"optimize": True}
        if suffix == ".jpg":
            save_kwargs["quality"] = 88
            im.convert("RGB").save(tmp, "JPEG", **save_kwargs)
        else:
            im.save(tmp, **save_kwargs)
    orig_kb = path.stat().st_size // 1024
    new_kb = tmp.stat().st_size // 1024
    print(f"[image-gen] auto-resized {path.name}: {orig_kb}KB -> {new_kb}KB ({REF_MAX_DIM}px max)")
    return tmp


def encode_data_url(path: Path) -> str:
    ext = path.suffix.lower().lstrip(".")
    mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp"}.get(ext, "png")
    b64 = base64.b64encode(path.read_bytes()).decode()
    return f"data:image/{mime};base64,{b64}"


def compose_prompt(prompt: str, negative: str) -> str:
    """Negative constraints ride in the prompt; no model has a negative_prompt field."""
    return f"{prompt} Avoid: {negative}" if negative else prompt


def image_bytes(ref: str) -> bytes:
    """Decode a data URI or download a hosted URL (curl uses the system CA store)."""
    if ref.startswith("data:"):
        return base64.b64decode(ref.split(",", 1)[1])
    return subprocess.run(["curl", "-fsSL", "--max-time", "120", ref], capture_output=True, check=True).stdout


def run_fal(model_id: str, inp: dict) -> tuple[list[str], float]:
    job = invoke("fal/run-model", {"model_id": model_id, "input": inp, "maxCostUsd": FAL_HOLD_USD})
    deadline = time.time() + POLL_LIMIT_SECONDS
    while True:
        if time.time() > deadline:
            sys.exit(f"fal job {job['jobId']} did not finish within {POLL_LIMIT_SECONDS}s; not resubmitted. "
                     f"Check it later with: deepspace integrations invoke fal/get-result "
                     f"-d '{{\"request_id\":\"{job['jobId']}\"}}' --json -y")
        time.sleep(POLL_SECONDS)
        d = invoke("fal/get-result", {"request_id": job["jobId"]}, retry_on=TRANSIENT)
        status = str(d.get("status", "")).upper()
        out = d.get("output") or d.get("result")
        if status == "COMPLETED" or out:
            urls = [img["url"] for img in (out or {}).get("images", [])]
            if not urls:
                sys.exit(f"fal returned no images: {json.dumps(d)[:600]}")
            return urls, float(d.get("cost") or d.get("costUsd") or 0)
        if status in ("FAILED", "ERROR", "CANCELLED"):
            sys.exit(f"fal run failed: {json.dumps(d)[:600]}")


def generate_gemini(prompt, aspect, resolution, refs) -> tuple[list[str], float]:
    if refs:
        inp = {"prompt": prompt, "image_urls": [encode_data_url(p) for p in refs],
               "resolution": resolution, "num_images": 1, "output_format": "jpeg"}
        if aspect:
            inp["aspect_ratio"] = aspect
        return run_fal(MODELS["nano-banana-3"]["edit"], inp)
    body = {"prompt": prompt, "model": "gemini-nano-banana-3", "imageSize": resolution}
    if aspect:
        body["aspectRatio"] = aspect
    d = invoke("gemini/generate-image", body, timeout_ms=SYNC_IMAGE_TIMEOUT_MS)
    if not d.get("base64Images"):
        sys.exit(f"No image in Gemini response (likely a content refusal): {str(d.get('text'))[:400]}")
    return d["base64Images"], float(d.get("costUsd") or 0)


def generate_openai(prompt, size, n, refs) -> tuple[list[str], float]:
    w, h = (int(x) for x in size.split("x"))
    inp = {"prompt": prompt, "image_size": {"width": w, "height": h}, "num_images": n, "output_format": "png"}
    if refs:
        inp["image_urls"] = [encode_data_url(p) for p in refs]
        return run_fal(MODELS["gpt-image-2"]["edit"], inp)
    return run_fal(MODELS["gpt-image-2"]["text"], inp)


def main():
    p = argparse.ArgumentParser(
        description="product-shots-image-gen — unified image generator (Nano Banana 3 + gpt-image-2 via DeepSpace)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--prompt", required=True)
    p.add_argument("--model", default=DEFAULT_MODEL, choices=sorted(MODELS),
                   help=f"Model (default: {DEFAULT_MODEL}). Use gpt-image-2 for on-image text.")
    p.add_argument(
        "--aspect-ratio",
        choices=sorted(OPENAI_SIZE_BY_RATIO.keys()),
        default=None,
        help="Aspect ratio. gpt-image-2: mapped to a pixel size. Nano Banana 3: passed natively.",
    )
    p.add_argument(
        "--size",
        default=None,
        help="gpt-image-2 only. Explicit pixel size (e.g., 1024x1024). Overrides --aspect-ratio.",
    )
    p.add_argument(
        "--resolution",
        default="2K",
        choices=["1K", "2K", "4K"],
        help="Nano Banana 3 only. Output resolution tier (default: 2K; 1K for cheap drafts).",
    )
    p.add_argument(
        "--negative-prompt",
        default=None,
        help="Concepts to avoid. Appended to prompt as 'Avoid: ...' (no API has true negative_prompt).",
    )
    p.add_argument("--n", type=int, default=1, help="gpt-image-2 only. Number of images (default: 1)")
    p.add_argument(
        "--reference-image",
        action="append",
        default=[],
        metavar="PATH",
        help="Reference image for image-to-image. Auto-resized to <=1024px. Repeatable.",
    )
    p.add_argument(
        "--output",
        default=None,
        help="Output path (default: ./output-<timestamp>.<ext>)",
    )
    args = p.parse_args()

    family = MODELS[args.model]["family"]
    size = args.size or OPENAI_SIZE_BY_RATIO.get(args.aspect_ratio or "", "1024x1024")

    ref_paths = []
    for raw in args.reference_image:
        p_in = Path(raw).expanduser()
        if not p_in.is_file():
            sys.exit(f"Reference image not found: {p_in}")
        ref_paths.append(maybe_resize(p_in))

    final_prompt = compose_prompt(args.prompt, args.negative_prompt)

    print(
        f"[image-gen] model={args.model} refs={len(ref_paths)} "
        f"aspect={args.aspect_ratio or 'default'}"
    )
    print(f"[image-gen] prompt='{final_prompt[:120]}'")
    t0 = time.time()

    if family == "openai":
        images, cost = generate_openai(final_prompt, size, args.n, ref_paths)
        ext = "png"
    else:
        images, cost = generate_gemini(final_prompt, args.aspect_ratio, args.resolution, ref_paths)
        ext = images[0].split(";", 1)[0].split("/")[-1] if images[0].startswith("data:") else "jpeg"

    elapsed = time.time() - t0
    out = Path(args.output).expanduser() if args.output else Path(f"output-{int(time.time())}.{ext}")
    out.parent.mkdir(parents=True, exist_ok=True)
    paths = [out] if len(images) == 1 else [out.with_stem(f"{out.stem}-{i + 1}") for i in range(len(images))]
    for path, ref in zip(paths, images):
        path.write_bytes(image_bytes(ref))

    print(
        f"[image-gen] OK {elapsed:.1f}s | cost=${cost:.4f} | "
        + " ".join(str(x) for x in paths)
    )


if __name__ == "__main__":
    main()
