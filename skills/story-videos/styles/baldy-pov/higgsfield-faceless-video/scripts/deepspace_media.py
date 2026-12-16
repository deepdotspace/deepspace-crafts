#!/usr/bin/env python3
"""Run this skill's paid generations through DeepSpace and save the results locally.

Every call goes through the DeepSpace CLI (`deepspace integrations invoke`) and is
billed to the user's DeepSpace account at the provider's cost. No provider keys.

    image   Nano Banana 3 on fal: text-only -> google/nano-banana-3,
            with --image references -> google/nano-banana-3/edit
    speech  ElevenLabs narration with word timings
            (elevenlabs/generate-speech-with-timestamps)
    fal     Any other fal model (video, music, song, voice change): pass the
            model's input as a JSON file; the first media result is downloaded

Usage:
    python3 deepspace_media.py image --aspect-ratio 16:9 --image hero.png \\
        --output frames/frame001.png < prompt.txt
    python3 deepspace_media.py speech --voice-id <id> --text-file narration.txt \\
        --output narration.mp3 --words words.json
    python3 deepspace_media.py fal --model minimax/h3/image-to-video \\
        --input clip01.json --output clip01.mp4

Each command prints one JSON receipt line with "status": "completed", the output
path and, for fal runs, the job ID, result URL and the references it was given.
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
RETRY_BACKOFF = (15, 30, 60, 90)
REFUSED = ("429", "Rate limit", "rate limit")   # the platform refused the call, so nothing was charged
TRANSIENT = REFUSED + ("503", "504", "timed out", "fetch failed")
FINAL_FAILURES = ("FAILED", "ERROR", "CANCELLED")
REF_MAX_BYTES = 3 * 1024 * 1024   # larger local references are downscaled to keep the request small
REF_MAX_DIM = 2048


def cli() -> list[str]:
    exe = shutil.which("deepspace")
    if exe:
        return [exe]
    sys.exit("DeepSpace CLI not found. Run: npm install -g deepspace && deepspace auth login")


def invoke(target: str, body: dict, retry_on: tuple = REFUSED, timeout_ms: int = 120000) -> dict:
    """Paid calls retry only on a 429 refusal: a timed-out paid call may already be
    running and billed, so it is reported, not resubmitted. Free polls pass TRANSIENT."""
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
    """Pass http(s) and data URLs through; inline local files as data URIs."""
    if ref.startswith(("http://", "https://", "data:")):
        return ref
    path = Path(ref).expanduser()
    if not path.is_file():
        sys.exit(f"Reference file not found: {path}")
    data, mime = path.read_bytes(), mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if mime.startswith("image/") and len(data) > REF_MAX_BYTES:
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


def first_media_url(out: dict) -> str | None:
    """The first media URL in a fal result: video, audio or image."""
    for key in ("video", "audio", "audio_file", "image", "file"):
        value = out.get(key)
        if isinstance(value, dict) and value.get("url"):
            return value["url"]
    for key in ("images", "videos", "audios", "audio_files", "files"):
        value = out.get(key)
        if isinstance(value, list) and value and isinstance(value[0], dict) and value[0].get("url"):
            return value[0]["url"]
    return None


def run_fal(model_id: str, inp: dict, timeout_s: int) -> tuple[str, str, dict]:
    job = invoke("fal/run-model", {"model_id": model_id, "input": inp, "maxCostUsd": FAL_HOLD_USD})
    job_id = job["jobId"]
    print(f"fal job {job_id} submitted ({model_id})", file=sys.stderr)
    deadline = time.time() + timeout_s
    while True:
        if time.time() > deadline:
            sys.exit(f"fal job {job_id} did not finish within {timeout_s}s; not resubmitted "
                     "(check it later with fal/get-result).")
        time.sleep(POLL_SECONDS)
        d = invoke("fal/get-result", {"request_id": job_id}, retry_on=TRANSIENT)
        status = str(d.get("status", "")).upper()
        out = d.get("output") or d.get("result")
        if status in FINAL_FAILURES:
            sys.exit(f"fal job {job_id} {status}: {json.dumps(d)[:600]}")
        if status == "COMPLETED" or out:
            url = first_media_url(out or {})
            if not url:
                sys.exit(f"fal job {job_id} returned no media: {json.dumps(d)[:600]}")
            return job_id, url, d


def save(source: str, output: Path) -> Path:
    output = output.expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    if source.startswith("data:"):
        output.write_bytes(base64.b64decode(source.split(",", 1)[1]))
    else:
        subprocess.run(["curl", "-fsSL", "--max-time", "300", "-o", str(output), source], check=True)
    return output.resolve()


def receipt(**fields) -> None:
    print(json.dumps({"status": "completed", **fields}, ensure_ascii=False))


def cmd_image(args) -> None:
    prompt = (args.prompt if args.prompt is not None else sys.stdin.read()).strip()
    if not prompt:
        sys.exit("Empty prompt.")
    inp = {"prompt": prompt, "resolution": args.resolution, "num_images": 1, "output_format": "png"}
    if args.aspect_ratio:
        inp["aspect_ratio"] = args.aspect_ratio
    model = "google/nano-banana-3"
    if args.image:
        inp["image_urls"] = [as_url(r) for r in args.image]
        model += "/edit"
    job_id, url, _ = run_fal(model, inp, args.timeout)
    out = save(url, Path(args.output))
    receipt(job_id=job_id, url=url, output=str(out), model=model, references=args.image)


def words_from_alignment(alignment: dict) -> list[dict]:
    """Group ElevenLabs per-character timings into timed words."""
    words, current, start, end = [], "", None, None
    chars = alignment["characters"]
    starts = alignment["character_start_times_seconds"]
    ends = alignment["character_end_times_seconds"]
    for ch, s, e in zip(chars, starts, ends):
        if ch.isspace():
            if current.strip():
                words.append({"word": current, "start": round(start, 3), "end": round(end, 3)})
            current, start = "", None
            continue
        if start is None:
            start = s
        current += ch
        end = e
    if current.strip():
        words.append({"word": current, "start": round(start, 3), "end": round(end, 3)})
    return words


def cmd_speech(args) -> None:
    text = Path(args.text_file).read_text(encoding="utf-8").strip() if args.text_file else args.text
    if not text:
        sys.exit("Pass --text or --text-file.")
    body = {"text": text, "voice_id": args.voice_id, "model_id": args.model,
            "output_format": "mp3_44100_128",
            "voice_settings": {"stability": args.stability, "similarity_boost": 0.75,
                               "style": args.style, "use_speaker_boost": True}}
    # a long continuous take is synthesized in one synchronous call, which can outlast the CLI's 120 s default
    d = invoke("elevenlabs/generate-speech-with-timestamps", body, timeout_ms=600000)
    output = Path(args.output).expanduser()
    if output.suffix.lower() == ".mp3":
        out = save(d["audioUrl"], output)
    else:
        mp3 = save(d["audioUrl"], output.with_suffix(".mp3"))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), str(output)], check=True)
        mp3.unlink()
        out = output.resolve()
    words = words_from_alignment(d["alignment"]) if d.get("alignment") else []
    if args.words:
        if not words:
            sys.exit("ElevenLabs returned no timing alignment; the audio was saved but no words file was written.")
        Path(args.words).write_text(json.dumps({"words": words, "source": "elevenlabs_alignment"},
                                               indent=1, ensure_ascii=False), encoding="utf-8")
    duration = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                               str(out)], capture_output=True, text=True).stdout.strip()
    receipt(output=str(out), words=args.words, voice_id=d.get("voice_id"), model=d.get("model_id"),
            characters=len(text), seconds=float(duration or 0))


def inline_local_files(value, key: str = ""):
    """Turn local file paths under *_url / *_urls keys into data URIs."""
    if isinstance(value, dict):
        return {k: inline_local_files(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [inline_local_files(v, key) for v in value]
    if isinstance(value, str) and key.endswith(("url", "urls")):
        return as_url(value)
    return value


def cmd_fal(args) -> None:
    raw = json.loads(Path(args.input).read_text(encoding="utf-8"))
    job_id, url, result = run_fal(args.model, inline_local_files(raw), args.timeout)
    out = save(url, Path(args.output))
    refs = [v for k, v in raw.items() if k.endswith("url") and isinstance(v, str)]
    refs += [x for k, v in raw.items() if k.endswith("urls") and isinstance(v, list) for x in v]
    receipt(job_id=job_id, url=url, output=str(out), model=args.model, references=refs,
            seed=(result.get("output") or {}).get("seed"))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)

    im = sub.add_parser("image", help="Nano Banana 3 image or reference edit on fal")
    im.add_argument("--prompt", help="Prompt text. Omit to read it from stdin.")
    im.add_argument("--image", action="append", default=[], metavar="PATH_OR_URL",
                    help="Reference image, repeatable, in the order the prompt names them. "
                         "Pass an earlier frame's result URL so the receipt records the lineage.")
    im.add_argument("--aspect-ratio", help="e.g. 16:9, 9:16, 1:1")
    im.add_argument("--resolution", default="2K", choices=["1K", "2K", "4K"])
    im.add_argument("--output", required=True)
    im.add_argument("--timeout", type=int, default=300, help="Polling limit in seconds (default 300)")
    im.set_defaults(func=cmd_image)

    sp = sub.add_parser("speech", help="ElevenLabs narration with word timings")
    sp.add_argument("--text")
    sp.add_argument("--text-file")
    sp.add_argument("--voice-id", required=True, help="From elevenlabs/list-voices")
    sp.add_argument("--model", default="eleven_v4",
                    help="eleven_v4 (default), eleven_v4_turbo, eleven_multilingual_v2, eleven_v3, ...")
    sp.add_argument("--stability", type=float, default=0.5)
    sp.add_argument("--style", type=float, default=0.0)
    sp.add_argument("--output", required=True, help=".mp3 as returned; any other suffix is transcoded with ffmpeg")
    sp.add_argument("--words", help="Write timed words JSON here (for the scene timeline and captions)")
    sp.set_defaults(func=cmd_speech)

    fa = sub.add_parser("fal", help="Any fal model; first media result is downloaded")
    fa.add_argument("--model", required=True, help="fal endpoint, confirmed runnable with fal/get-model")
    fa.add_argument("--input", required=True, help="JSON file with the model input; local paths in *_url(s) are inlined")
    fa.add_argument("--output", required=True)
    fa.add_argument("--timeout", type=int, default=1200, help="Polling limit in seconds (default 1200)")
    fa.set_defaults(func=cmd_fal)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
