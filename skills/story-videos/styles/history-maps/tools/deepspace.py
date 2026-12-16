#!/usr/bin/env python3
"""
deepspace.py — every paid model call in this repo goes through the DeepSpace CLI.

One account, no provider keys: `npm install -g deepspace && deepspace auth login`.
Usage is billed to the DeepSpace account at the provider's cost.

  invoke(target, body)           one integration call, e.g. invoke("elevenlabs/generate-speech", {...})
  run_fal(model, input, max_usd) start a fal model run, poll it, return {"output": ..., "cost": ...}
  data_uri(path)                 a local file as a data: URI (fal accepts these wherever it wants a *_url)
  save_url(url, path)            download a result url (or decode a data: URI) to a file
"""
import base64
import json
import mimetypes
import os
import subprocess
import sys
import tempfile
import time

CLI = os.environ.get("DEEPSPACE_CLI", "deepspace")


def invoke(target, body, timeout_ms=300000):
    """Run `deepspace integrations invoke <target> --json -y` and return the parsed JSON.
    The body goes through a temp file so large data: URIs never hit the argv limit."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        body_file = f.name
    try:
        r = subprocess.run([CLI, "integrations", "invoke", target, "--json", "-y",
                            "-f", body_file, f"--timeout={timeout_ms}"],
                           capture_output=True, text=True)
    except FileNotFoundError:
        sys.exit("DeepSpace CLI not found. Install it: npm install -g deepspace && deepspace auth login")
    finally:
        os.unlink(body_file)
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        # Not JSON (the CLI crashed or timed out): report it as a failed call; callers decide what that means.
        return {"ok": False, "error": f"{target} gave no JSON: {r.stdout[-800:]} {r.stderr[-800:]}"}


def _rate_limited(resp):
    return not resp.get("ok", True) and "429" in json.dumps(resp)[:800]


def run_fal(model, inp, max_usd, timeout=900, log=print):
    """fal/run-model then poll fal/get-result for at most `timeout` seconds. maxCostUsd is a
    hold; the run is charged fal's actual cost, returned as result["cost"] (can be None).
    A submit is retried only when the platform refused it for rate limiting; any other
    error, a timeout or a lost connection is raised with the request id, never resubmitted,
    so a job that is already running is not paid for twice. A failed or unreadable poll (a
    passing network or fal error) counts as still pending until the timeout."""
    for attempt in range(20):
        job = invoke("fal/run-model", {"model_id": model, "input": inp, "maxCostUsd": max_usd})
        if job.get("ok"):
            break
        if not _rate_limited(job):
            raise RuntimeError(f"fal/run-model {model}: {json.dumps(job)[:800]}")
        log(f"  (fal rate limit, retrying in {min(60, 15 * (attempt + 1))}s)")
        time.sleep(min(60, 15 * (attempt + 1)))
    else:
        raise RuntimeError(f"fal/run-model {model}: still rate limited")
    jid = job["data"]["jobId"]
    log(f"  queued {model}: {jid}")
    t0 = time.time()
    last_error = ""
    while True:
        if time.time() - t0 > timeout:
            raise RuntimeError(f"fal run {jid} not finished after {int(timeout)}s"
                               f"{' (last poll error: ' + last_error + ')' if last_error else ''}; it may still be running, "
                               f"so do not resubmit. Re-poll fal/get-result with request_id={jid}")
        time.sleep(6)
        r = invoke("fal/get-result", {"request_id": jid})
        if not r.get("ok", True):
            last_error = json.dumps(r)[:400]
            continue
        d = r.get("data") or {}
        if d.get("status") == "COMPLETED":
            out = d.get("output") or d.get("result") or {}
            cost = d.get("costUsd")
            return {"request_id": jid, "output": out, "cost": cost, "raw": d}
        if d.get("status") in ("FAILED", "ERROR", "CANCELLED"):
            raise RuntimeError(f"fal run {jid} failed: {json.dumps(r)[:800]}")


def data_uri(path):
    ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
    with open(path, "rb") as f:
        return f"data:{ctype};base64,{base64.b64encode(f.read()).decode()}"


def save_url(url, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if url.startswith("data:"):
        with open(path, "wb") as f:
            f.write(base64.b64decode(url.split(",", 1)[1]))
    else:
        subprocess.run(["curl", "-sSfL", "-o", path, url], check=True)
    return path
