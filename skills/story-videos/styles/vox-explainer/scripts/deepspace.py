#!/usr/bin/env python3
"""
DeepSpace client for vox-director.

Every model call runs through the DeepSpace CLI (`deepspace integrations invoke`),
which bills the user's DeepSpace account at the provider's cost, so no provider
API keys are needed. Media models run on fal: `fal/run-model` starts a job and
returns its id, `fal/get-result` polls it.

Setup: `npm install -g deepspace && deepspace auth login`.

Notes:
  1. Request bodies go through stdin (`-f -`), so large inline files (data: URIs)
     never hit the shell's argument-length limit.
  2. A paid start is retried only when fal clearly refused it (429, busy). Any other
     error is reported, never resubmitted: the first job may already be running and
     billing. A failed or unreadable poll counts as "still running"; only a job whose
     status is FAILED, ERROR or CANCELLED is final. Callers bound polling with a deadline.
  3. `maxCostUsd` is a hold, not a price: the run is charged fal's actual cost.
     fal requires a hold of at least $2 for models priced per unit, token or second.
"""
import base64
import json
import mimetypes
import os
import shutil
import subprocess
import time


class DeepSpaceError(RuntimeError):
    pass


def _cli() -> list:
    exe = shutil.which("deepspace")
    if not exe:
        raise DeepSpaceError("The DeepSpace CLI is not installed. Run: "
                             "npm install -g deepspace && deepspace auth login")
    return [exe]


def call(target: str, body: dict, timeout_ms: int = 300000) -> dict:
    """Invoke one DeepSpace integration endpoint and return its JSON envelope."""
    r = subprocess.run(_cli() + ["integrations", "invoke", target, "--json", "-y",
                                 "-f", "-", "--timeout", str(timeout_ms)],
                       input=json.dumps(body), capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise DeepSpaceError(f"{target} failed: {r.stdout[-600:]} {r.stderr[-600:]}")


def _busy(resp: dict) -> bool:
    return not resp.get("ok", True) and "429" in json.dumps(resp)[:800]


# ---------------------------------------------------------------- fal jobs

def submit(model: str, inp: dict, hold_usd: float) -> str:
    """Start a fal model run; return its job id. Retries only while fal is busy (429)."""
    body = {"model_id": model, "input": inp, "maxCostUsd": hold_usd}
    for attempt in range(20):
        resp = call("fal/run-model", body)
        if resp.get("ok"):
            return resp["data"]["jobId"]
        if not _busy(resp):
            raise DeepSpaceError(f"{model}: {resp.get('error') or json.dumps(resp)[:400]}")
        time.sleep(min(60, 10 * (attempt + 1)))
    raise DeepSpaceError(f"{model}: fal stayed busy (429); try again later")


def status(job_id: str) -> dict:
    """Normalize one poll to {status: pending|completed|failed, output, cost, error}."""
    try:
        resp = call("fal/get-result", {"request_id": job_id})
    except DeepSpaceError as e:           # CLI or network hiccup: the job may still be running
        return {"status": "pending", "output": None, "cost": None, "error": str(e)}
    if not resp.get("ok", True):          # 429 or a transient 5xx on the poll, not on the job
        return {"status": "pending", "output": None, "cost": None,
                "error": resp.get("error") or json.dumps(resp)[:300]}
    d = resp.get("data", {})
    st = str(d.get("status", "")).upper()
    if st == "COMPLETED":
        out = d.get("output") or d.get("result") or {}
        return {"status": "completed", "output": media_url(out), "cost": d.get("costUsd"),
                "raw": out, "error": None}
    if st in ("FAILED", "ERROR", "CANCELLED"):
        return {"status": "failed", "output": None, "cost": d.get("costUsd"),
                "error": json.dumps(d)[:300]}
    return {"status": "pending", "output": None, "cost": None, "error": None}


def media_url(out: dict):
    """First media URL in a fal output (images, image, video, audio, audio_file)."""
    if isinstance(out, dict):
        for key in ("images", "image", "video", "audio", "audio_file", "audio_url"):
            v = out.get(key)
            if isinstance(v, list) and v:
                v = v[0]
            if isinstance(v, dict) and v.get("url"):
                return v["url"]
            if isinstance(v, str) and v:
                return v
    return None


def run(model: str, inp: dict, hold_usd: float,
        interval: int = 6, timeout_s: int = 1200) -> dict:
    """Blocking run: submit, poll until done, return the final status dict."""
    jid = submit(model, inp, hold_usd)
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        time.sleep(interval)
        s = status(jid)
        if s["status"] == "completed":
            return s
        if s["status"] == "failed":
            raise DeepSpaceError(f"{model} {jid} failed: {s['error']}")
    raise DeepSpaceError(f"{model} {jid} timed out after {timeout_s}s")


# ---------------------------------------------------------------- files

def upload(file_path: str) -> str:
    """Return a URL a fal model can read for a local file: an inline data: URI."""
    mime = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
    with open(file_path, "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode()}"


def download(url: str, dest: str) -> str:
    if url.startswith("data:"):
        with open(dest, "wb") as f:
            f.write(base64.b64decode(url.split(",", 1)[1]))
    else:
        subprocess.run(["curl", "-sL", "--retry", "3", "-o", dest, url], check=True)
    if not os.path.exists(dest) or os.path.getsize(dest) == 0:
        raise DeepSpaceError(f"download produced empty file: {url[:120]}")
    return dest


if __name__ == "__main__":
    import sys
    if "--ping" in sys.argv:
        s = run("google/nano-banana-3", {"prompt": "a tiny red seal stamp on white paper, minimalist",
                                         "aspect_ratio": "1:1", "resolution": "1K"}, hold_usd=2)
        print("image ok:", s["output"], "cost:", s["cost"])
    else:
        print("usage: python3 deepspace.py --ping")
