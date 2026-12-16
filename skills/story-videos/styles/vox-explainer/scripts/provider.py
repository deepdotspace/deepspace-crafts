#!/usr/bin/env python3
"""
Provider abstraction — the pluggable media backend the pipeline stages talk to.

DeepSpace is the default backend: every model runs on fal through the DeepSpace CLI,
billed to the user's DeepSpace account, so no provider keys are needed. Stages call a
Provider (submit_image/video/audio, remove_bg, get_status, upload, download) instead of
a concrete client, so adding a backend is: subclass Provider + one registry entry.
Stages pass each model's own fal input fields (image_url, image_urls, aspect_ratio, ...).
Pick a backend per project with beats.json `{"provider": "deepspace"}` (default).

The layer is a thin in-process wrapper — zero extra network hops, so it does NOT
slow the pipeline; the only cost is the API latency, which is unchanged.
"""
import time
from abc import ABC, abstractmethod

import deepspace


class ProviderError(RuntimeError):
    pass


class Provider(ABC):
    """The surface the stages need. get_status normalizes every backend's polling
    response to {status: pending|completed|failed, output: <url|None>, error}."""
    name = "base"

    @abstractmethod
    def submit_image(self, model, prompt, **params): ...
    @abstractmethod
    def submit_video(self, model, prompt, **params): ...
    @abstractmethod
    def submit_audio(self, model, **params): ...
    @abstractmethod
    def remove_bg(self, model, image_url, **params): ...
    @abstractmethod
    def get_status(self, job_id): ...
    @abstractmethod
    def upload(self, path): ...
    @abstractmethod
    def download(self, url, dest): ...


class DeepSpaceProvider(Provider):
    """fal models through `deepspace integrations invoke fal/run-model` + `fal/get-result`.

    Holds (`maxCostUsd`) per kind of job: fal needs at least $2 for unit-, token- or
    second-priced models; $4 covers a 15 s Seedance Fast or Kling clip at 720p.
    """
    name = "deepspace"
    HOLD_USD = {"image": 2, "video": 4, "audio": 2}

    def submit_image(self, model, prompt, **params):
        return deepspace.submit(model, {"prompt": prompt, **params}, self.HOLD_USD["image"])

    def submit_video(self, model, prompt, **params):
        return deepspace.submit(model, {"prompt": prompt, **params}, self.HOLD_USD["video"])

    def submit_audio(self, model, **params):
        return deepspace.submit(model, params, self.HOLD_USD["audio"])

    def remove_bg(self, model, image_url, **params):
        return deepspace.submit(model, {"image_url": image_url, **params}, self.HOLD_USD["image"])

    def get_status(self, job_id):
        return deepspace.status(job_id)

    def upload(self, path):
        return deepspace.upload(path)

    def download(self, url, dest):
        return deepspace.download(url, dest)


_REGISTRY = {"deepspace": DeepSpaceProvider}


def get_provider(name=None):
    """Return a Provider instance by name (default 'deepspace')."""
    name = (name or "deepspace").lower()
    if name not in _REGISTRY:
        raise ProviderError(f"unknown provider '{name}'; available: {list(_REGISTRY)}")
    return _REGISTRY[name]()


def run_jobs(prov, specs, *, poll_s=3, max_retries=2, deadline_s=900):
    """Submit + poll a batch of jobs, resubmitting any that FAIL.

    specs: dict of key -> submit() callable returning a job id. A job fal reports as
    FAILED, ERROR or CANCELLED is resubmitted (fresh id) up to `max_retries` times. A slow
    job, or one whose poll errors, is never resubmitted: fal keeps running and billing it,
    so a second copy would be charged twice. Polling stops at `deadline_s`.
    Returns key -> output URL (or None). Prints progress like the old loops did.
    """
    st = {}
    for key, submit in specs.items():
        st[key] = {"pid": submit(), "tries": 0}
        print(f"[{key}] submitted {st[key]['pid']}")

    done = {}
    deadline = time.time() + deadline_s
    while len(done) < len(specs) and time.time() < deadline:
        time.sleep(poll_s)
        for key, submit in specs.items():
            if key in done:
                continue
            s = st[key]
            r = prov.get_status(s["pid"])
            status = r["status"]
            if status == "completed":
                done[key] = r["output"]
                cost = r.get("cost")
                print(f"[{key}] done" + (f" (${cost})" if cost is not None else ""))
            elif status == "failed":
                if s["tries"] < max_retries:
                    s["tries"] += 1
                    s["pid"] = submit()
                    print(f"[{key}] failed -> resubmit #{s['tries']} ({s['pid']})")
                else:
                    done[key] = None
                    print(f"[{key}] FAILED: {(r.get('error') or '')[:120]}")
    for key in specs:
        if key not in done:
            print(f"[{key}] still running at the deadline ({st[key]['pid']}); not resubmitted — "
                  f"check it with fal/get-result before re-running this stage")
            done[key] = None
    return done
