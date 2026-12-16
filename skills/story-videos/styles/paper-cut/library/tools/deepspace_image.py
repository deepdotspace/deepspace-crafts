# Generate a backdrop, texture or prop with Nano Banana 3 on fal through DeepSpace.
#   usage: python3 deepspace_image.py OUT.jpg|OUT.png "prompt" [--aspect 9:16] [--resolution 2K] [--transparent] [--ref IMG ...]
#     --transparent  true RGBA PNG (props); OUT must end in .png
#     --ref IMG      style-match against local images (google/nano-banana-3/edit), e.g. a library backdrop
#   Prints {"out", "model", "cost", "job", "url"} as JSON before downloading, so a failed download can be fetched again. Add the style-lock suffix from references/asset-prompts.md to every prompt; no text in images.
import argparse, base64, json, mimetypes, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from deepspace import fal  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("prompt")
ap.add_argument("--aspect", default="9:16"); ap.add_argument("--resolution", default="2K")
ap.add_argument("--transparent", action="store_true"); ap.add_argument("--ref", nargs="*", default=[])
a = ap.parse_args()

fmt = "png" if a.out.endswith(".png") else "jpeg"
if a.transparent and fmt != "png":
    sys.exit("--transparent needs an OUT ending in .png")
inp = {"prompt": a.prompt, "aspect_ratio": a.aspect, "resolution": a.resolution, "output_format": fmt, "num_images": 1}
if a.transparent:
    inp["background"] = "transparent"
model = "google/nano-banana-3"
if a.ref:
    model += "/edit"
    inp["image_urls"] = [f"data:{mimetypes.guess_type(p)[0] or 'image/jpeg'};base64,{base64.b64encode(open(p, 'rb').read()).decode()}"
                         for p in a.ref]
r = fal(model, inp, hold_usd=2)
url = (r["output"].get("images") or [{}])[0].get("url")
if not url:
    sys.exit(f"{model}: no image in {json.dumps(r['output'])[:300]}")
print(json.dumps({"out": a.out, "model": model, "cost": r["cost"], "job": r["job"], "url": url}), flush=True)
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", a.out, url], check=True)   # curl uses the system certificates
