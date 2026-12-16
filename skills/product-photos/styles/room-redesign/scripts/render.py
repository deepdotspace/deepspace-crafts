#!/usr/bin/env python3
"""
Interior Vibing — DeepSpace bridge

Models (all called through the DeepSpace CLI, billed to your DeepSpace account
at the provider's cost; no API keys):
  Analysis:   anthropic/chat-completion, claude-haiku-5-5 (vision + text)
  Generation: fal/run-model google/nano-banana-3/edit (Nano Banana 3 — edits the room photo)

Setup:
  npm install -g deepspace && deepspace auth login
  pip install Pillow

Usage:
  python render.py analyze --image room.jpg
  python render.py render --image room.jpg --prompt "detailed design prompt"
  python render.py edit --image room.jpg --prompt "change the bedding to white linen"
"""

import argparse
import base64
import io
import json
import sys
import shutil
import subprocess
import time
from pathlib import Path

# ─── Config ──────────────────────────────────────────────────────────

OUTPUT_DIR = ".stilo-output"
ANALYSIS_MODEL = "claude-haiku-5-5"               # Fast, great at vision understanding
IMAGE_MODEL = "google/nano-banana-3/edit"         # Nano Banana 3 edit — best image generation
FAL_HOLD_USD = 2                                  # fal hold per run; charged fal's actual cost
REF_MAX_DIM = 2048                                # room photo is downscaled before sending
RETRY_BACKOFF = (15, 30, 60, 90)                  # seconds; fal returns 429 under load
POLL_LIMIT_SECONDS = 600                          # stop waiting on a fal job after 10 minutes
REFUSED = ("429", "Rate limit")                   # refused by the platform, so nothing was charged
TRANSIENT = REFUSED + ("503", "504", "timed out", "fetch failed")
CHAT_TIMEOUT_MS = 900_000                          # chat calls answer only when done; the CLI default is 120 s

# ─── Setup ───────────────────────────────────────────────────────────

def ensure_deps():
    """Check dependencies."""
    try:
        from PIL import Image
    except ImportError:
        print("❌ Missing: Pillow")
        print("   Run: pip install Pillow")
        sys.exit(1)
    if not shutil.which("deepspace"):
        print("❌ DeepSpace CLI not found.")
        print("   Run: npm install -g deepspace && deepspace auth login")
        sys.exit(1)


def deepspace(target: str, body: dict, retry_on: tuple = REFUSED, timeout_ms: int = 0) -> dict:
    """Call one DeepSpace integration endpoint and return its data. Paid calls retry
    only on a 429 refusal (a timed-out paid call may already be billed); the free
    fal/get-result poll passes TRANSIENT."""
    cli = [shutil.which("deepspace")]
    for attempt in range(len(RETRY_BACKOFF) + 1):
        r = subprocess.run(cli + ["integrations", "invoke", target, "-f", "-", "--json", "-y"]
                           + (["--timeout", str(timeout_ms)] if timeout_ms else []),
                           input=json.dumps(body), capture_output=True, text=True)
        try:
            res = json.loads(r.stdout)
        except json.JSONDecodeError:
            res = {"ok": False, "error": (r.stdout + r.stderr).strip()[-600:]}
        if res.get("ok"):
            return res["data"]
        err = str(res.get("error", ""))
        if not any(code in err for code in retry_on) or attempt == len(RETRY_BACKOFF):
            print(f"❌ {target} failed: {err[:600]}")
            if "auth" in err.lower() or "login" in err.lower():
                print("   Run: deepspace auth login")
            sys.exit(1)
        print(f"⏳ {target} busy, retrying in {RETRY_BACKOFF[attempt]}s...")
        time.sleep(RETRY_BACKOFF[attempt])


def jpeg_b64(image_path: str) -> str:
    """Downscale the photo to <= REF_MAX_DIM and return it as base64 JPEG."""
    from PIL import Image
    with Image.open(image_path) as im:
        im.thumbnail((REF_MAX_DIM, REF_MAX_DIM))
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "JPEG", quality=90)
    return base64.b64encode(buf.getvalue()).decode()


def nano_banana_edit(prompt: str, image_path: str, aspect_ratio: str, resolution: str, output_path: str) -> bool:
    """Run Nano Banana 3 edit on the room photo through DeepSpace and save the result."""
    job = deepspace("fal/run-model", {
        "model_id": IMAGE_MODEL,
        "maxCostUsd": FAL_HOLD_USD,
        "input": {
            "prompt": prompt,
            "image_urls": [f"data:image/jpeg;base64,{jpeg_b64(image_path)}"],
            "aspect_ratio": aspect_ratio,
            "resolution": resolution,
            "num_images": 1,
            "output_format": "png",
        },
    })
    deadline = time.time() + POLL_LIMIT_SECONDS
    while True:
        if time.time() > deadline:
            print(f"⚠️  fal job {job['jobId']} did not finish within {POLL_LIMIT_SECONDS}s; not resubmitted.")
            return False
        time.sleep(6)
        d = deepspace("fal/get-result", {"request_id": job["jobId"]}, retry_on=TRANSIENT)
        out = d.get("output") or d.get("result")
        status = str(d.get("status", "")).upper()
        if status == "COMPLETED" or out:
            images = (out or {}).get("images") or []
            if not images:
                return False
            Path(output_path).write_bytes(subprocess.run(["curl", "-fsSL", "--max-time", "120", images[0]["url"]], capture_output=True, check=True).stdout)
            print(f"💵 Cost: ${float(d.get('cost') or d.get('costUsd') or 0):.4f}")
            return True
        if status in ("FAILED", "ERROR", "CANCELLED"):
            print(f"⚠️  Run failed: {json.dumps(d)[:400]}")
            return False


def ensure_output_dir():
    """Create .stilo-output/ if it doesn't exist."""
    Path(OUTPUT_DIR).mkdir(exist_ok=True)
    return OUTPUT_DIR


def copy_before_image(image_path: str) -> str:
    """Copy the uploaded image to .stilo-output/before.*"""
    src = Path(image_path)
    if not src.exists():
        print(f"❌ Image not found: {image_path}")
        sys.exit(1)

    dst = Path(OUTPUT_DIR) / f"before{src.suffix}"
    if src.resolve() != dst.resolve():
        shutil.copy2(src, dst)
    print(f"📷 Before image: {dst}")
    return str(dst)


# ─── Commands ────────────────────────────────────────────────────────

def cmd_analyze(args):
    """
    Analyze a room photo using claude-haiku-5-5 through DeepSpace.
    Saves analysis to .stilo-output/analysis.txt
    """
    ensure_output_dir()
    before_path = copy_before_image(args.image)

    system = """You are a professional interior designer and architectural assessor.
You analyze rooms with the precision of an architect and the eye of a photographer.
Every observation must be SPECIFIC to THIS room — never generic.

Instead of "hardwood floors" say "medium-warm white oak, ~5-inch planks, satin finish, 
good condition with minor wear paths near entry."

Analyze the photo and provide a structured assessment:

1. ROOM TYPE & SIZE — Type, estimated L×W×ceiling height (use furniture as scale)
2. FLOOR — Material, color tone, plank/tile size, condition (1-5 with reasoning)
3. WALLS — Color (approximate hex), finish, condition, features (molding, texture)
4. NATURAL LIGHT — Window count, estimated orientation (from shadows), quality
5. ARTIFICIAL LIGHT — Fixture types, adequacy, layers
6. FIXED ELEMENTS — Everything that can't easily change (counters, cabinets, tile, built-ins)
7. EXISTING FURNITURE — Each item: style, color, condition, keep/replace/remove recommendation
8. ARCHITECTURAL STYLE — Era, style name, quality tier
9. SPATIAL FLOW — Entry points, primary sightline, focal wall, dead zones, best photo angle
10. BEST ASSET — The single best design feature of this room
11. BIGGEST PROBLEM — The single biggest design issue to address
12. MISSING ESSENTIALS — What the room clearly needs but doesn't have

FORMAT: Clean readable sections with headers. Not JSON."""

    print(f"🔍 Analyzing room with {ANALYSIS_MODEL}...")

    data = deepspace("anthropic/chat-completion", {
        "model": ANALYSIS_MODEL,
        "max_tokens": 4096,
        "temperature": 0.3,
        "system": system,
        "messages": [{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": jpeg_b64(before_path)}},
            {"type": "text", "text": "Analyze this room in full detail for interior design purposes."},
        ]}],
    }, timeout_ms=CHAT_TIMEOUT_MS)
    blocks = data.get("content") or []
    analysis = "".join(b.get("text", "") for b in blocks if isinstance(b, dict)) or str(data.get("text", ""))

    analysis_path = Path(OUTPUT_DIR) / "analysis.txt"
    analysis_path.write_text(analysis)
    print(f"📋 Analysis saved: {analysis_path}")
    print(f"\n{'='*60}\n")
    print(analysis)

    return analysis


def cmd_render(args):
    """
    Generate a redesigned room rendering using Nano Banana 3 edit.
    Saves to .stilo-output/after.png
    """
    from PIL import Image

    ensure_output_dir()
    before_path = copy_before_image(args.image)

    # Build prompt
    parts = [f"""Redesign this room. Keep the existing architecture, windows, and 
fixed elements (floors, counters, built-ins) intact. Transform the furnishings, 
decor, and styling.

DESIGN BRIEF:
{args.prompt}"""]

    if args.purpose:
        parts.append(f"\nPURPOSE: This redesign is for {args.purpose}.")
    if args.style:
        parts.append(f"\nSTYLE DIRECTION: {args.style}.")

    parts.append("""
OUTPUT: A photorealistic interior photograph. Professional real estate photography 
quality. Natural lighting with warm color temperature. Magazine editorial standard.
Camera angle from the doorway at 4-foot height showing full room depth.
The image must look like a REAL photograph, not an AI rendering.""")

    full_prompt = "\n".join(parts)

    # Determine output path and aspect ratio
    output_path = args.output or str(Path(OUTPUT_DIR) / "after.png")
    aspect_ratio = args.aspect_ratio or "4:3"
    resolution = args.resolution or "2K"

    print(f"🎨 Generating rendering with {IMAGE_MODEL}...")
    print(f"   Resolution: {resolution}, Aspect ratio: {aspect_ratio}")
    print(f"   Prompt: {full_prompt[:150]}...")

    image_saved = nano_banana_edit(full_prompt, before_path, aspect_ratio, resolution, output_path)
    if image_saved:
        pil_img = Image.open(output_path)
        print(f"✅ Rendering saved: {output_path} ({pil_img.size[0]}×{pil_img.size[1]})")
    else:
        print("⚠️  No image generated. Possible reasons:")
        print("   - Prompt triggered safety filters")
        print("   - Try rephrasing or simplifying the prompt")

    return output_path if image_saved else None


def cmd_edit(args):
    """
    Edit specific areas of a room photo using Nano Banana 3 edit.
    Saves to .stilo-output/after.png
    """
    from PIL import Image

    ensure_output_dir()
    before_path = copy_before_image(args.image)

    prompt = f"""Edit this room photograph with these specific changes ONLY.
Keep everything else exactly as-is.

CHANGES:
{args.prompt}

The result must look like a real photograph — same lighting, perspective, architecture.
Professional interior photography quality. Only modify what was described."""

    output_path = args.output or str(Path(OUTPUT_DIR) / "after.png")
    aspect_ratio = args.aspect_ratio or "4:3"
    resolution = args.resolution or "2K"

    print(f"✏️  Editing room with {IMAGE_MODEL}...")

    image_saved = nano_banana_edit(prompt, before_path, aspect_ratio, resolution, output_path)
    if image_saved:
        pil_img = Image.open(output_path)
        print(f"✅ Edit saved: {output_path} ({pil_img.size[0]}×{pil_img.size[1]})")

    if not image_saved:
        print("⚠️  No image generated. Try rephrasing the edit request.")

    return output_path if image_saved else None


# ─── CLI ─────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Interior Vibing — room analysis and redesign through DeepSpace",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Models (through DeepSpace):
  analyze → claude-haiku-5-5 via anthropic/chat-completion (fast vision understanding)
  render  → google/nano-banana-3/edit via fal/run-model (Nano Banana 3)
  edit    → google/nano-banana-3/edit

Examples:
  python render.py analyze --image room.jpg
  python render.py render --image room.jpg --prompt "Warm Scandinavian bedroom with white linen bedding, oak nightstands, brass lamps, large abstract art above headboard" --resolution 2K
  python render.py render --image room.jpg --prompt "..." --purpose "airbnb listing" --style "warm scandinavian" --aspect-ratio 4:3
  python render.py edit --image room.jpg --prompt "Replace dated brass fixtures with matte black, add white towels"

All outputs saved to .stilo-output/ in the current directory.
"""
    )
    sub = parser.add_subparsers(dest="command")

    # Analyze
    p1 = sub.add_parser("analyze", help="Analyze a room photo (claude-haiku-5-5)")
    p1.add_argument("--image", required=True, help="Path to room photo")

    # Render
    p2 = sub.add_parser("render", help="Generate redesigned room (Nano Banana 3 edit)")
    p2.add_argument("--image", required=True, help="Path to original room photo")
    p2.add_argument("--prompt", required=True, help="Detailed design prompt (80+ words)")
    p2.add_argument("--output", help=f"Output path (default: {OUTPUT_DIR}/after.png)")
    p2.add_argument("--style", help="Style direction, e.g. 'warm scandinavian'")
    p2.add_argument("--purpose", help="Design purpose, e.g. 'airbnb listing'")
    p2.add_argument("--aspect-ratio", default="4:3",
                     help="Image aspect ratio: 1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9 (default: 4:3)")
    p2.add_argument("--resolution", default="2K",
                     help="Output resolution: 1K, 2K, 4K (default: 2K)")

    # Edit
    p3 = sub.add_parser("edit", help="Edit specific areas (Nano Banana 3 edit)")
    p3.add_argument("--image", required=True, help="Path to room photo")
    p3.add_argument("--prompt", required=True, help="What to change")
    p3.add_argument("--output", help=f"Output path (default: {OUTPUT_DIR}/after.png)")
    p3.add_argument("--aspect-ratio", default="4:3", help="Aspect ratio (default: 4:3)")
    p3.add_argument("--resolution", default="2K", help="Resolution: 1K, 2K, 4K (default: 2K)")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    ensure_deps()

    if args.command == "analyze":
        cmd_analyze(args)
    elif args.command == "render":
        cmd_render(args)
    elif args.command == "edit":
        cmd_edit(args)


if __name__ == "__main__":
    main()
