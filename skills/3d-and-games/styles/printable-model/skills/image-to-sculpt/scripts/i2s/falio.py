"""Every paid call goes through `call`: budget check, request id written to case.json BEFORE waiting, raw result
saved next to the files it produced. Calls run on fal through the DeepSpace CLI (`deepspace integrations invoke
fal/run-model`, then `fal/get-result`), billed to the user's DeepSpace account: no fal key.

Endpoints (fal.ai, via DeepSpace):
  google/nano-banana-2.1/edit   new views of the same subject; drawing -> 3D render restyle
  fal-ai/nano-banana-pro        an input image from a text idea
  fal-ai/birefnet/v2            subject mask
  fal-ai/sam-3-1/image          a mask from a text prompt (pick one subject in a busy image; part masks)
  microsoft/moge-3              metric point cloud + intrinsics of the photo (depth and focal length), and the
                                normal maps of every view (camera frame), the main shape signal
"""
import base64
import functools
import json
import mimetypes
import os
import re
import shutil
import subprocess
import time
import urllib.parse
import urllib.request

# estimated USD per call, for the budget guard (check the fal dashboard for exact billing)
PRICE = {"google/nano-banana-2.1/edit": 0.15, "fal-ai/nano-banana-pro": 0.15, "fal-ai/birefnet/v2": 0.005,
         "fal-ai/sam-3-1/image": 0.01, "microsoft/moge-3": 0.02}


class BudgetError(RuntimeError):
    pass


@functools.cache
def have_deepspace():
    """the DeepSpace CLI is installed and signed in (checked once per run); otherwise the offline route is used"""
    if shutil.which("deepspace") is None:
        return False
    return subprocess.run(["deepspace", "auth", "whoami"], capture_output=True).returncode == 0


def _ds(target, body):
    """one DeepSpace integration call through its CLI; returns `data`. A clear refusal (429, rate limit) is retried;
    a dropped connection is retried only for read-only calls, so a paid run is never submitted twice."""
    if not have_deepspace():
        raise SystemExit("DeepSpace is not ready: npm install -g deepspace && deepspace auth login")
    transient = r"429|rate limit" if target == "fal/run-model" else r"429|rate limit|fetch failed"
    for k in range(6):
        r = subprocess.run(["deepspace", "integrations", "invoke", target, "--json", "-y", "-f", "-"],
                           input=json.dumps(body), capture_output=True, text=True)
        try:
            reply = json.loads(r.stdout)
        except ValueError:
            raise RuntimeError(f"{target}: {(r.stdout + r.stderr).strip()[-600:]} (logged in? deepspace auth login)")
        if reply.get("ok") is not False:
            return reply.get("data") or {}
        if re.search(transient, str(reply.get("error")), re.I) and k < 5:
            time.sleep(10 * (k + 1))
            continue
        raise RuntimeError(f"{target}: {reply.get('error')}")


def submit(endpoint, args, est):
    """start a run; the hold (maxCostUsd) must cover the run, and fal's compute-priced models want at least $2"""
    return _ds("fal/run-model", {"model_id": endpoint, "input": args, "maxCostUsd": max(2.0, 3 * est)})["jobId"]


def wait(request_id, timeout=1800):
    """poll until the run settles; returns (output, actual cost in USD or None)"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(4)
        d = _ds("fal/get-result", {"request_id": request_id})
        status = str(d.get("status", "")).upper()
        if status == "COMPLETED":
            for _ in range(3):  # the billed cost settles a few seconds after the output
                if d.get("costUsd") is not None:
                    break
                time.sleep(3)
                d = _ds("fal/get-result", {"request_id": request_id})
            if d.get("error"):
                raise RuntimeError(f"fal run {request_id} failed: {d['error']}")
            return d.get("output") or {}, d.get("costUsd")
        if status in ("FAILED", "ERROR", "CANCELLED"):
            raise RuntimeError(f"fal run {request_id} failed: {d.get('error') or status}")
    raise RuntimeError(f"fal run {request_id} still running after {timeout}s; nothing was resubmitted")


def upload(path):
    """a local image as a data URI (fal reads it inline; no storage upload)"""
    mime = mimetypes.guess_type(str(path))[0] or "image/png"
    with open(path, "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode()}"


def download(url, path, tries=3):
    """fetch a result file; only https links are followed (urllib would also open file:// and ftp://)"""
    if urllib.parse.urlparse(str(url)).scheme != "https":
        raise ValueError(f"refusing to download a non-https link: {str(url)[:80]}")
    for k in range(tries):
        try:
            urllib.request.urlretrieve(url, path)
            return path
        except Exception:
            if k == tries - 1:
                raise
            time.sleep(2 * (k + 1))


def call(case, endpoint, args, purpose, raw_json=None, lock=None):
    """submit, record the request id, then wait for the result (never a blind resubmit)"""
    est = PRICE.get(endpoint, 0.05)
    if lock:
        lock.acquire()
    try:
        budget = float(case.cfg.get("settings", {}).get("budget_usd", 4.0))
        if case.fal_spent() + est > budget + 1e-9:
            raise BudgetError(f"fal budget ${budget:.2f} would be exceeded by {purpose} (${case.fal_spent():.2f} "
                              f"spent, est. ${est:.2f}). Raise settings.budget_usd in case.json if intended.")
        request_id = submit(endpoint, args, est)
        entry = {"endpoint": endpoint, "request_id": request_id, "purpose": purpose, "est_usd": est,
                 "submitted": time.strftime("%Y-%m-%dT%H:%M:%S")}
        case.cfg.setdefault("fal", []).append(entry)
        case.save()
    finally:
        if lock:
            lock.release()
    r, cost = wait(request_id)
    if cost is not None:
        entry["usd"] = cost
        if lock:
            with lock:
                case.save()
        else:
            case.save()
    if raw_json:
        json.dump({"endpoint": endpoint, "request_id": entry["request_id"], "arguments":
                   {k: v for k, v in args.items() if k not in ("image_url", "image_urls")}, "result": r},
                  open(raw_json, "w"), indent=1)
    return r
