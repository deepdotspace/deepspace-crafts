"""Run Apify Actors through the DeepSpace CLI (`deepspace integrations invoke`).

The user needs a logged-in DeepSpace CLI (`npm install -g deepspace && deepspace auth login`);
no Apify token. Usage is billed to their DeepSpace account at Apify's cost.
"""
from __future__ import annotations

import json
import subprocess
import time

TERMINAL = ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT")


def call(target: str, body: dict) -> dict:
    r = subprocess.run(
        ["deepspace", "integrations", "invoke", target, "--json", "-y", "-d", json.dumps(body)],
        capture_output=True, text=True,
    )
    try:
        out = json.loads(r.stdout)
    except ValueError:
        raise RuntimeError(f"{target} failed: {r.stdout[-500:]} {r.stderr[-500:]}")
    if not out.get("ok"):
        raise RuntimeError(f"{target} failed: {json.dumps(out)[:800]}")
    return out["data"]


def start_actor(actor_id: str, actor_input: dict, max_items: int | None = None,
                max_charge_usd: float = 1.0, timeout: int = 600) -> str:
    """Start a run and return its jobId."""
    body = {"actorId": actor_id, "input": actor_input, "maxTotalChargeUsd": max_charge_usd, "timeout": timeout}
    if max_items:
        body["maxItems"] = max_items
    return call("apify/run-actor", body)["jobId"]


def wait_run(job_id: str) -> tuple[list[dict], float]:
    """Poll a run until it finishes; return (items, cost_usd). Raises if it didn't succeed."""
    while True:
        time.sleep(6)
        run = call("apify/get-run", {"runId": job_id})
        if run["status"] in TERMINAL:
            break
    if run["status"] != "SUCCEEDED":
        raise RuntimeError(f"run {job_id} ended {run['status']}: {run.get('statusMessage')}")
    items = list(run.get("items") or [])
    while True:  # page the rest of the dataset
        page = call("apify/get-run", {"runId": job_id, "offset": len(items)}).get("items") or []
        if not page:
            break
        items += page
    return items, run.get("costUsd") or 0.0


def run_actor(actor_id: str, actor_input: dict, max_items: int | None = None,
              max_charge_usd: float = 1.0, timeout: int = 600) -> tuple[list[dict], float]:
    """Run an Apify Actor through DeepSpace; return (items, cost_usd)."""
    return wait_run(start_actor(actor_id, actor_input, max_items, max_charge_usd, timeout))
