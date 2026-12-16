#!/usr/bin/env python3
"""
gen_clip.py — AI video clips via fal, called through DeepSpace (channel shorts).

Model-agnostic BY DESIGN: the fal model id is just a string, so
swapping models is a --model flag, never a code change. Extra model-specific inputs pass
through with --set key=value. Saves the mp4 + a sidecar .json (model, payload, request id,
billed cost) for reproducibility.

Usage:
  python tools/gen_clip.py --prompt "..." --out shorts/ch-1-rate-limiting/assets/hook.mp4
  python tools/gen_clip.py --model bytedance/seedance-2.0/mini/image-to-video --prompt "..." \\
      --set image_url=ai-shorts/x/shots/01.png --set 'duration="4"' --out clip.mp4

  --model     fal model id (default: bytedance/seedance-2.0/mini/text-to-video; discover others
              with `echo '{"q":"video"}' | deepspace integrations invoke fal/list-models --json -y -f -`
              and check inputs + price with fal/get-model)
  --prompt    text prompt (sent as "prompt")
  --aspect    aspect_ratio (default 9:16)
  --set k=v   any extra payload field, repeatable (numbers/bools auto-parsed; JSON accepted).
              A *_url value that is a local file path is sent as a data: URI (no upload step).
  --max-usd   spend hold for the run (default 3; token-priced models like Seedance need >= 2);
              the run is charged fal's actual cost
  --timeout   seconds to wait (default 1200)
  --dry-run   print the payload, no API call

Needs the DeepSpace CLI, logged in (npm install -g deepspace && deepspace auth login).
Costs are per-model (fal/get-model shows the price) — check before generating; state the
cost when proposing a clip in a video plan.
"""
import json
import os
import sys
import time

from deepspace import data_uri, run_fal, save_url

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODEL = "bytedance/seedance-2.0/mini/text-to-video"


def get_arg(args, name, default=None):
    return args[args.index(name) + 1] if name in args else default


def parse_val(v):
    try:
        return json.loads(v)
    except (ValueError, json.JSONDecodeError):
        return v


def find_video_url(obj):
    """Walk any response schema for the first video-looking url."""
    if isinstance(obj, dict):
        u = obj.get("url")
        if isinstance(u, str) and (".mp4" in u or "video" in obj.get("content_type", "")):
            return u
        for v in obj.values():
            found = find_video_url(v)
            if found:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = find_video_url(v)
            if found:
                return found
    return None


def main():
    args = sys.argv[1:]
    model = get_arg(args, "--model", DEFAULT_MODEL)
    prompt = get_arg(args, "--prompt")
    out = get_arg(args, "--out")
    aspect = get_arg(args, "--aspect", "9:16")
    max_usd = float(get_arg(args, "--max-usd", "3"))
    timeout = float(get_arg(args, "--timeout", "1200"))
    dry = "--dry-run" in args

    if not prompt or not out:
        sys.exit("need --prompt and --out (see file header)")

    # audio off by default: voice is ElevenLabs, sound is the SFX pipeline (--set generate_audio=true to override)
    payload = {"prompt": prompt, "aspect_ratio": aspect, "generate_audio": False}
    for i, a in enumerate(args):
        if a == "--set":
            k, _, v = args[i + 1].partition("=")
            payload[k] = parse_val(v)

    print(f"model = {model}")
    print("payload =", json.dumps(payload, indent=2)[:600])
    if dry:
        print("[dry-run] no API call.")
        return

    for k, v in payload.items():
        if k.endswith("_url") and isinstance(v, str) and os.path.isfile(v):
            payload[k] = data_uri(v)

    try:
        res = run_fal(model, payload, max_usd, timeout)
    except RuntimeError as e:
        sys.exit(str(e))
    url = find_video_url(res["output"])
    if not url:
        sys.exit("no video url in response:\n" + json.dumps(res["output"])[:800])

    save_url(url, out)
    print(f"video -> {os.path.relpath(out, ROOT)}  ({os.path.getsize(out)//1024}KB)  cost ${res['cost']}")

    sidecar = os.path.splitext(out)[0] + ".json"
    with open(sidecar, "w", encoding="utf-8") as f:
        logged = {k: (v[:40] + "...") if isinstance(v, str) and v.startswith("data:") else v
                  for k, v in payload.items()}
        json.dump({"model": model, "payload": logged, "request_id": res["request_id"],
                   "source_url": url, "cost_usd": res["cost"], "created": time.strftime("%Y-%m-%dT%H:%M:%S")},
                  f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"meta  -> {os.path.relpath(sidecar, ROOT)}")


if __name__ == "__main__":
    main()
