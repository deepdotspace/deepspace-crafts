"""Minimal fal client that runs every call through DeepSpace (`deepspace integrations invoke fal/...`), so no fal
key is needed: log in once with `npm install -g deepspace && deepspace auth login`. Usage is billed to the DeepSpace
account at fal's cost. Same interface as before: submit(endpoint, payload) -> job, wait(job) -> result, download()."""
import json, os, subprocess, tempfile, time, urllib.request

DEEPSPACE = os.environ.get("DEEPSPACE", "deepspace")

def call(target, body):
    """One `deepspace integrations invoke` call; returns its `data`. The body goes through a temp file, so large
    inputs (data URIs) never hit the command-line length limit."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f); path = f.name
    try:
        r = subprocess.run([DEEPSPACE, "integrations", "invoke", target, "--body-file", path, "--json", "-y"],
                           capture_output=True, text=True, timeout=180)
    except FileNotFoundError:
        raise SystemExit("The deepspace CLI is not installed. Run: npm install -g deepspace && deepspace auth login")
    finally:
        os.unlink(path)
    try:
        out = json.loads(r.stdout)
    except ValueError:
        raise RuntimeError(f"{target} failed: {(r.stdout + r.stderr)[-600:]}")
    if not out.get("ok"):
        raise RuntimeError(f"{target} failed: {out.get('error') or out}")
    return out["data"]

def submit(endpoint, payload, hold_usd=3):
    """Start a fal run. hold_usd is a hold, not a cap: the run is charged fal's actual cost."""
    for attempt in range(6):
        try:
            return {"request_id": call("fal/run-model", {"model_id": endpoint, "input": payload, "maxCostUsd": hold_usd})["jobId"],
                    "endpoint": endpoint}
        except RuntimeError as e:  # only a rate-limited start (429) is retried: it never ran, so it was never charged
            if attempt == 5 or not ("429" in str(e) or "rate limit" in str(e).lower()): raise
            print(f"  fal busy, retrying in {15 * (attempt + 1)} s", flush=True); time.sleep(15 * (attempt + 1))

def wait(job, poll=6, budget=900, label=""):
    t0 = time.time(); last = None
    while time.time() - t0 < budget:
        try:
            s = call("fal/get-result", {"request_id": job["request_id"]})
        except RuntimeError as e:
            print(f"  [{label}] poll error, retrying: {str(e)[:200]}", flush=True); time.sleep(poll); continue
        st = s.get("status")
        if st != last: print(f"  [{label}] {st} @ {time.time()-t0:5.0f}s", flush=True); last = st
        if st == "COMPLETED":
            if s.get("error"): raise RuntimeError(f"{label}: {s['error']}")
            return s.get("output") or s.get("result") or {}
        if st in ("FAILED", "CANCELLED", "ERROR"): raise RuntimeError(f"{label}: {st} {s}")
        time.sleep(poll)
    raise TimeoutError(f"{label}: no result in {budget}s (request {job['request_id']}; poll it again with wait())")

def download(url, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent":"tiny-voxel-batch"}), timeout=300) as r, open(path,"wb") as f:
                while True:
                    b = r.read(1<<20)
                    if not b: break
                    f.write(b)
            return path
        except Exception:
            if attempt == 3: raise
            time.sleep(2)

SEEDREAM = "bytedance/seedream/v5/pro/text-to-image"
HUNYUAN  = "fal-ai/hunyuan-3d/v3.1/pro/image-to-3d"

def concept_payload(prompt, n=4):
    return {"prompt": prompt, "image_size": {"width": 1024, "height": 1024}, "num_images": n, "output_format": "png"}

def mesh_payload(image_url, face_count=100000):
    return {"input_image_url": image_url, "generate_type": "Normal", "enable_pbr": True, "face_count": face_count}
