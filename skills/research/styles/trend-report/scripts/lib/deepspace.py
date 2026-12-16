"""DeepSpace client: every paid data call in this skill goes through it.

The skill shells out to the DeepSpace CLI (``npm install -g deepspace`` then
``deepspace auth login``), so the user needs no provider keys: usage is billed
to their DeepSpace account at the provider's cost.

    call("twitterapi/search-tweets", {"query": "..."})  -> response ``data``
    run_actor("user/actor", {...}, max_items=10)       -> dataset items
    run_fal("fal-ai/...", {...})                       -> model output

``LAST30DAYS_DEEPSPACE=off`` turns the DeepSpace lanes off for a run.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from typing import Any

from . import log

CLI_ENV = "LAST30DAYS_DEEPSPACE_CLI"
OFF_ENV = "LAST30DAYS_DEEPSPACE"
CALL_TIMEOUT_SECONDS = 90
POLL_SECONDS = 6
TERMINAL_RUN_STATES = {"SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"}

_spent_lock = threading.Lock()
_spent_usd = 0.0


class DeepSpaceError(RuntimeError):
    """A DeepSpace call that returned ``ok: false`` or no JSON."""

    def __init__(self, message: str, code: str | None = None):
        super().__init__(message)
        self.code = code


def _cli() -> str | None:
    return os.environ.get(CLI_ENV) or shutil.which("deepspace")


def available() -> bool:
    """True when the DeepSpace CLI is installed and not switched off."""
    if (os.environ.get(OFF_ENV) or "").strip().lower() in {"0", "off", "false", "no"}:
        return False
    return _cli() is not None


def spent_usd() -> float:
    """Total ``costUsd`` reported by DeepSpace calls in this process."""
    return _spent_usd


def _record_cost(target: str, data: Any) -> None:
    """Add a call's reported ``costUsd`` to the run total and print a receipt."""
    global _spent_usd
    if isinstance(data, dict) and isinstance(data.get("costUsd"), (int, float)):
        with _spent_lock:
            _spent_usd += float(data["costUsd"])
        log.source_log("DeepSpace", f"{target} ${data['costUsd']:.4f}", tty_only=False)


def call(
    target: str, body: dict, *, timeout: float = CALL_TIMEOUT_SECONDS, record_cost: bool = True,
) -> Any:
    """Invoke one DeepSpace integration endpoint and return its ``data``."""
    cli = _cli()
    if not cli:
        raise DeepSpaceError("DeepSpace CLI not found (npm install -g deepspace)", "not_installed")
    try:
        proc = subprocess.run(
            # The body goes on stdin: audio data URIs outgrow the argv limit.
            [cli, "integrations", "invoke", target, "--json", "-y", "-f", "-"],
            input=json.dumps(body), capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(f"DeepSpace {target} timed out after {timeout:.0f}s") from exc
    try:
        payload = json.loads(proc.stdout)
    except (json.JSONDecodeError, TypeError):
        tail = (proc.stdout or proc.stderr or "").strip()[-300:]
        raise DeepSpaceError(f"DeepSpace {target} returned no JSON: {tail}") from None
    if not isinstance(payload, dict) or not payload.get("ok"):
        payload = payload if isinstance(payload, dict) else {}
        raise DeepSpaceError(
            f"DeepSpace {target} failed: {payload.get('error') or payload.get('code') or 'unknown error'}",
            payload.get("code"),
        )
    data = payload.get("data")
    if record_cost:
        _record_cost(target, data)
    return data


def run_actor(
    actor_id: str,
    actor_input: dict,
    *,
    max_items: int,
    max_charge_usd: float = 0.5,
    timeout_seconds: int = 180,
    deadline_monotonic: float | None = None,
) -> list[dict]:
    """Start an Apify actor through DeepSpace, poll it, and return its items."""
    started = call("apify/run-actor", {
        "actorId": actor_id,
        "input": actor_input,
        "maxItems": max_items,
        "maxTotalChargeUsd": max_charge_usd,
        "timeout": timeout_seconds,
    })
    run_id = (started or {}).get("jobId")
    if not run_id:
        raise DeepSpaceError(f"apify/run-actor {actor_id} returned no jobId")
    give_up = time.monotonic() + timeout_seconds + 30
    if deadline_monotonic is not None:
        give_up = min(give_up, deadline_monotonic)
    while True:
        time.sleep(POLL_SECONDS)
        # Each poll reports the run's cost so far; record it once, at the end.
        run = call("apify/get-run", {"runId": run_id, "offset": 0}, record_cost=False) or {}
        status = str(run.get("status") or "").upper()
        if status in TERMINAL_RUN_STATES:
            _record_cost(f"apify {actor_id}", run)
            items = list(run.get("items") or [])
            page = items
            while page and len(items) < max_items:
                page = call(
                    "apify/get-run", {"runId": run_id, "offset": len(items)}, record_cost=False,
                ).get("items") or []
                items.extend(page)
            items = [item for item in items if isinstance(item, dict)]
            if status != "SUCCEEDED" and not items:
                raise DeepSpaceError(f"Apify actor {actor_id} ended {status}")
            log.source_log("DeepSpace", f"{actor_id} {status}: {len(items)} items", tty_only=False)
            return items
        if time.monotonic() >= give_up:
            raise TimeoutError(f"Apify actor {actor_id} still {status or 'starting'} at the deadline")


def run_fal(model_id: str, model_input: dict, *, timeout_seconds: float = 180) -> dict:
    """Start a fal model through DeepSpace, poll it, and return its output."""
    started = call("fal/run-model", {"model_id": model_id, "input": model_input}, timeout=timeout_seconds)
    request_id = (started or {}).get("jobId")
    if not request_id:
        raise DeepSpaceError(f"fal/run-model {model_id} returned no jobId")
    give_up = time.monotonic() + timeout_seconds
    while True:
        time.sleep(POLL_SECONDS / 3)
        result = call("fal/get-result", {"request_id": request_id}, record_cost=False) or {}
        if result.get("error"):
            raise DeepSpaceError(f"fal {model_id} failed: {result['error']}")
        if str(result.get("status") or "").upper() == "COMPLETED":
            _record_cost(f"fal {model_id}", result)
            return result.get("output") or {}
        if time.monotonic() >= give_up:
            raise TimeoutError(f"fal {model_id} still {result.get('status') or 'queued'} at the deadline")
