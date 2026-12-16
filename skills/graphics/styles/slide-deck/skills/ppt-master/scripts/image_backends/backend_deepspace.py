#!/usr/bin/env python3
"""
DeepSpace image generation backend (the default).

Runs every request through the DeepSpace CLI, so no provider API key is needed:
usage is billed to the signed-in DeepSpace account at the provider's cost.

  Text-to-image (default model gemini-nano-banana-3, i.e. Nano Banana 3):
    deepspace integrations invoke gemini/generate-image
  Reference-image edits and transparent backgrounds (Gemini on DeepSpace takes
  text only, so these go to fal's Nano Banana 3):
    deepspace integrations invoke fal/run-model   -> jobId   (google/nano-banana-3/edit)
    deepspace integrations invoke fal/get-result  -> poll until COMPLETED
  Any other model id runs on fal (check it with fal/get-model; it must be runnable).

Setup (once):
  npm install -g deepspace
  deepspace auth login

Configuration keys:
  DEEPSPACE_MODEL   (optional; default gemini-nano-banana-3)
"""

import sys
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from console_encoding import configure_utf8_stdio  # noqa: E402

configure_utf8_stdio()

if __name__ == "__main__":
    print(__doc__)
    print("Use via: python3 skills/ppt-master/scripts/image_gen.py \"prompt\" --backend deepspace")
    raise SystemExit(0 if any(arg in {"-h", "--help", "help"} for arg in sys.argv[1:]) else 1)

import base64
import json
import mimetypes
import os
import shutil
import subprocess
import time

from image_backends.backend_common import (
    MAX_RETRIES,
    decode_data_uri,
    download_image,
    is_rate_limit_error,
    nearest_aspect_ratio,
    normalize_image_size,
    note_aspect_ratio,
    resolve_output_path,
    retry_delay,
    save_image_bytes,
)


SUPPORTS_REFERENCE_IMAGE = True
SUPPORTS_BACKGROUND = True

DEFAULT_MODEL = "gemini-nano-banana-3"
FAL_FALLBACK_MODEL = "google/nano-banana-3"
VALID_ASPECT_RATIOS = [
    "1:1", "1:4", "1:8", "2:3", "3:2", "3:4", "4:1",
    "4:3", "4:5", "5:4", "8:1", "9:16", "16:9", "21:9",
]
VALID_SIZES = {"1K", "2K", "4K"}
FAL_HOLD_USD = 2  # fal per-unit models need a $2 hold; the run is charged fal's actual cost.
POLL_SECONDS = 6
POLL_TIMEOUT_SECONDS = 600
# gemini/generate-image answers only when the image is done; the CLI's 120 s default
# can cut off a render that is still billed.
CLI_TIMEOUT_MS = 600_000


class DeepSpaceError(RuntimeError):
    """A failed DeepSpace CLI call; the message carries the CLI's error code and text."""


class FalJobError(DeepSpaceError):
    """A fal job that was already submitted (and may be billed) failed or timed out.
    Never resubmitted automatically."""


def _cli(target: str, body: dict) -> dict:
    """Invoke one DeepSpace integration and return its parsed JSON result."""
    exe = shutil.which("deepspace")
    if not exe:
        raise FileNotFoundError(
            "DeepSpace CLI not found. Run: npm install -g deepspace && deepspace auth login"
        )
    proc = subprocess.run(
        [exe, "integrations", "invoke", target, "-f", "-", "--json", "-y", "--timeout", str(CLI_TIMEOUT_MS)],
        input=json.dumps(body), capture_output=True, text=True,
    )
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise DeepSpaceError(f"{target}: {(proc.stdout + proc.stderr).strip()[-600:]}") from None
    if not result.get("ok"):
        raise DeepSpaceError(f"{target}: {result.get('code')}: {result.get('error')}")
    return result.get("data") or {}


def _data_uri(path: str) -> str:
    mime = mimetypes.guess_type(path)[0] or "image/png"
    return f"data:{mime};base64,{base64.b64encode(Path(path).read_bytes()).decode()}"


def _print_cost(data: dict) -> None:
    cost = data.get("costUsd", data.get("cost"))
    if cost is not None:
        print(f"  Cost:         ${cost}")


def _run_fal(model: str, payload: dict) -> dict:
    job = _cli("fal/run-model", {"model_id": model, "input": payload, "maxCostUsd": FAL_HOLD_USD})
    job_id = job["jobId"]
    deadline = time.time() + POLL_TIMEOUT_SECONDS
    while time.time() < deadline:
        time.sleep(POLL_SECONDS)
        try:
            data = _cli("fal/get-result", {"request_id": job_id})
        except DeepSpaceError as exc:
            # The job is already paid for: keep polling through transient errors
            # instead of resubmitting it.
            if is_rate_limit_error(exc) or "502" in str(exc) or "503" in str(exc):
                continue
            raise FalJobError(f"fal job {job_id}: {exc}") from exc
        status = str(data.get("status", "")).upper()
        if status in {"FAILED", "ERROR", "CANCELLED"}:
            raise FalJobError(f"fal job {job_id} {status}: {json.dumps(data)[:600]}")
        output = data.get("output") or data.get("result")
        if status == "COMPLETED" or output:
            _print_cost(data)
            return output or {}
    raise FalJobError(f"fal job {job_id} did not finish within {POLL_TIMEOUT_SECONDS}s; not resubmitted")


def _generate_image(prompt: str, aspect_ratio: str, image_size: str,
                    output_dir: str, filename: str, model: str,
                    reference_image: str = None, background: str = None) -> str:
    print("[DeepSpace]")
    print(f"  Model:        {model}{' (edit)' if reference_image else ''}")
    print(f"  Prompt:       {prompt[:120]}{'...' if len(prompt) > 120 else ''}")
    print(f"  Aspect Ratio: {aspect_ratio}")
    print(f"  Size:         {image_size}")
    print()
    print("  [..] Generating...", flush=True)
    start = time.time()

    if model.startswith("gemini-"):
        data = _cli("gemini/generate-image", {
            "prompt": prompt, "model": model,
            "aspectRatio": aspect_ratio, "imageSize": image_size,
        })
        images = data.get("base64Images") or []
        if not images:
            raise DeepSpaceError(f"gemini/generate-image returned no image: {data.get('text', '')[:300]}")
        print(f"  [DONE] ({time.time() - start:.1f}s)")
        _print_cost(data)
        image_bytes, content_type = decode_data_uri(images[0])
        path = resolve_output_path(prompt, output_dir, filename, ".png")
        return save_image_bytes(image_bytes, path, content_type=content_type)

    payload = {
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": image_size,
        "num_images": 1,
        "output_format": "png",
    }
    if background:
        payload["background"] = background
    fal_model = model
    if reference_image:
        fal_model = model if model.endswith("/edit") else f"{model}/edit"
        payload["image_urls"] = [_data_uri(reference_image)]
    output = _run_fal(fal_model, payload)
    images = output.get("images") or []
    url = images[0].get("url") if images else None
    if not url:
        raise DeepSpaceError(f"fal output missing image URL: {json.dumps(output)[:600]}")
    print(f"  [DONE] ({time.time() - start:.1f}s)")
    path = resolve_output_path(prompt, output_dir, filename, ".png")
    if url.startswith("data:"):
        image_bytes, content_type = decode_data_uri(url)
        return save_image_bytes(image_bytes, path, content_type=content_type)
    return download_image(url, path)


def generate(prompt: str,
             aspect_ratio: str = "1:1", image_size: str = "1K",
             output_dir: str = None, filename: str = None,
             model: str = None, reference_image: str = None,
             background: str = None, max_retries: int = MAX_RETRIES) -> str:
    """Generate (or, with reference_image, edit) one image through DeepSpace.

    Only a platform refusal (rate limit / 429) is retried. Any other failure,
    including a timeout after a paid call was sent, is raised as-is so the
    user is never charged twice for the same image.
    """
    requested_ratio = aspect_ratio
    aspect_ratio = nearest_aspect_ratio(aspect_ratio, VALID_ASPECT_RATIOS)
    note_aspect_ratio(requested_ratio, aspect_ratio)
    image_size = normalize_image_size(image_size)
    if image_size not in VALID_SIZES:
        raise ValueError(f"Unsupported image size '{image_size}' for deepspace. Supported: 1K, 2K, 4K.")
    resolved_model = model or os.environ.get("DEEPSPACE_MODEL") or DEFAULT_MODEL
    if resolved_model.startswith("gemini-") and (reference_image or background):
        resolved_model = FAL_FALLBACK_MODEL

    last_error = None
    for attempt in range(max_retries + 1):
        try:
            return _generate_image(prompt, aspect_ratio, image_size, output_dir, filename,
                                   resolved_model, reference_image, background)
        except Exception as exc:
            last_error = exc
            if isinstance(exc, FalJobError) or not is_rate_limit_error(exc):
                raise
            if attempt >= max_retries:
                break
            delay = retry_delay(attempt, rate_limited=True, exc=last_error)
            print(f"\n  [WARN] Rate limit hit. Retrying in {delay}s...")
            time.sleep(delay)

    raise RuntimeError(f"Failed after {max_retries + 1} attempts. Last error: {last_error}") from last_error
