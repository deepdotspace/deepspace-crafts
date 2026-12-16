#!/usr/bin/env python3
"""
gen_image.py — in-video AI images via Nano Banana on fal, called through DeepSpace (channel shorts).

General-purpose sibling of gen_thumbnail.py (which stays thumbnail-specialized): generates
an illustration/atmosphere/still frame for a video beat, saves PNG + a sidecar .json
(prompt, model, refs, seed, billed cost) so any render can be reproduced or re-rolled.

Model presets (each is a text-only model + its reference-image "edit" variant; the edit
variant is used automatically whenever --ref is given):
  pro   -> fal-ai/nano-banana-pro      | fal-ai/nano-banana-pro/edit   (Nano Banana Pro, ~$0.15/img)
  fast  -> google/nano-banana-2.1      | fal-ai/nano-banana-2/edit     (Nano Banana 2, cheaper)
Any raw fal model id is also accepted (refs are sent to it as image_urls).

Usage:
  python tools/gen_image.py --prompt "..." --out shorts/ch-1-rate-limiting/assets/night.png
  python tools/gen_image.py --prompt-file p.txt --model pro --aspect 9:16 --out x.png
  python tools/gen_image.py --prompt "..." --ref media/library/faces/a.jpg --out x.png
  --aspect 9:16 (default, vertical shorts) | 16:9 | 1:1 ...   --size 1K|2K|4K (default 2K)
  --seed N   --dry-run

Needs the DeepSpace CLI, logged in (npm install -g deepspace && deepspace auth login).
Reference images are OPTIONAL and explicit (no default face kit here — that's
gen_thumbnail.py's behavior).
"""
import json
import os
import sys
import time

from deepspace import data_uri, run_fal, save_url

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRESETS = {
    "pro": ("fal-ai/nano-banana-pro", "fal-ai/nano-banana-pro/edit"),
    "fast": ("google/nano-banana-2.1", "fal-ai/nano-banana-2/edit"),
}
DEFAULT_MODEL = "fast"
MAX_USD = 2  # spend hold; per-"unit" priced models need a $2 hold, the run is charged actual cost


def get_arg(args, name, default=None):
    return args[args.index(name) + 1] if name in args else default


def get_args_multi(args, name):
    return [args[i + 1] for i, a in enumerate(args) if a == name]


def rel(p):
    try:
        return os.path.relpath(p, ROOT)
    except ValueError:
        return p


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args

    prompt = get_arg(args, "--prompt")
    pf = get_arg(args, "--prompt-file")
    if pf:
        prompt = open(pf, encoding="utf-8").read()
    out = get_arg(args, "--out")
    if not prompt or not out:
        sys.exit("need --prompt/--prompt-file and --out (see file header)")

    model = get_arg(args, "--model", DEFAULT_MODEL)
    aspect = get_arg(args, "--aspect", "9:16")
    size = get_arg(args, "--size", "2K")
    seed = get_arg(args, "--seed")
    seed = int(seed) if seed is not None else None
    refs = [r for r in get_args_multi(args, "--ref") if os.path.exists(r)]
    if model in PRESETS:
        model = PRESETS[model][1 if refs else 0]

    print(f"model={model}  aspect={aspect}  size={size}  seed={seed}")
    print(f"refs ({len(refs)}):", ", ".join(rel(r) for r in refs) or "(none)")
    print(f"out -> {rel(out)}")
    if dry:
        print("[dry-run] validated; no API call.")
        return

    inp = {"prompt": prompt, "aspect_ratio": aspect, "resolution": size,
           "num_images": 1, "output_format": "png"}
    if seed is not None:
        inp["seed"] = seed
    if refs:
        inp["image_urls"] = [data_uri(r) for r in refs]
    try:
        res = run_fal(model, inp, MAX_USD, timeout=300)
    except RuntimeError as e:
        sys.exit(f"image generation failed: {e}")
    images = res["output"].get("images") or []
    if not images:
        sys.exit("No image returned (safety block / refusal / wrong model id?): "
                 + json.dumps(res["output"])[:300])
    if res["output"].get("description"):
        print("  model text:", res["output"]["description"][:300])

    save_url(images[0]["url"], out)
    print(f"  png  -> {rel(out)}  ({os.path.getsize(out)//1024}KB)  cost ${res['cost']}")

    sidecar = os.path.splitext(out)[0] + ".json"
    with open(sidecar, "w", encoding="utf-8") as f:
        json.dump({"prompt": prompt, "model": model, "aspect_ratio": aspect,
                   "image_size": size, "seed": seed, "refs": [rel(r) for r in refs],
                   "request_id": res["request_id"], "cost_usd": res["cost"],
                   "created": time.strftime("%Y-%m-%dT%H:%M:%S")}, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"  meta -> {rel(sidecar)}")


if __name__ == "__main__":
    main()
