# Paid model calls for the library, all through the DeepSpace CLI (`deepspace integrations invoke`).
# DeepSpace bills the user's account at the provider's cost, so no ElevenLabs or fal keys are needed.
# Setup once: npm install -g deepspace && deepspace auth login   (check: deepspace auth whoami)
#   call(target, body)        one endpoint, body sent on stdin (-f -), returns the JSON envelope
#   fal(model, inp, hold)     submit a fal job, poll it (bounded), return {"output", "cost"}
# Rules: a paid submit is retried only when the platform refused it (429 / rate limit). After a timeout or a
# network error nothing is resubmitted, because the first job may be running and billing; the error names the job.
import json, shutil, subprocess, sys, time


class DeepSpaceError(RuntimeError):
    pass


def call(target, body, timeout_ms=300000):
    exe = shutil.which("deepspace")
    if not exe:
        raise DeepSpaceError("the DeepSpace CLI is missing: npm install -g deepspace && deepspace auth login")
    r = subprocess.run([exe, "integrations", "invoke", target, "--json", "-y", "-f", "-", "--timeout", str(timeout_ms)],
                       input=json.dumps(body), capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise DeepSpaceError(f"{target}: no JSON back (do not resubmit blindly): {r.stdout[-400:]} {r.stderr[-400:]}")


def refused(resp):
    """True when the platform turned the request away before running it (rate limit), so a retry is safe."""
    s = json.dumps(resp)[:1000].lower()
    return not resp.get("ok", True) and ("429" in s or "rate limit" in s or "too many requests" in s)


def call_paid(target, body, tries=6):
    """A paid synchronous call (for example ElevenLabs speech). Retries only on a refusal."""
    for attempt in range(tries):
        resp = call(target, body)
        if resp.get("ok"):
            return resp
        if not refused(resp):
            raise DeepSpaceError(f"{target}: {json.dumps(resp)[:400]}")
        time.sleep(min(60, 15 * (attempt + 1)))
    raise DeepSpaceError(f"{target}: still rate limited, try again later")


def fal(model, inp, hold_usd=2, timeout_s=300, interval=6):
    """Run one fal model. Polls for at most timeout_s (5 min suits images; pass 1200 for video)."""
    body = {"model_id": model, "input": inp, "maxCostUsd": hold_usd}
    for attempt in range(8):
        resp = call("fal/run-model", body)
        if resp.get("ok"):
            break
        if not refused(resp):
            raise DeepSpaceError(f"{model}: {json.dumps(resp)[:400]}")
        print(f"fal busy, waiting {min(60, 15 * (attempt + 1))} s", file=sys.stderr)
        time.sleep(min(60, 15 * (attempt + 1)))
    else:
        raise DeepSpaceError(f"{model}: fal stayed busy (429), try again later")
    job = resp["data"]["jobId"]
    print(f"{model}: job {job} submitted", file=sys.stderr)
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        time.sleep(interval)
        try:
            r = call("fal/get-result", {"request_id": job})
        except DeepSpaceError:
            continue                                   # a failed poll is not a failed job
        d = r.get("data") or {}
        st = str(d.get("status", "")).upper()
        if st == "COMPLETED":
            return {"output": d.get("output") or d.get("result") or {}, "cost": d.get("costUsd"), "job": job}
        if st in ("FAILED", "ERROR", "CANCELLED"):
            raise DeepSpaceError(f"{model} job {job} {st}: {json.dumps(d)[:400]}")
    raise DeepSpaceError(f"{model} job {job} still running after {timeout_s} s; check it with fal/get-result, do not resubmit")
