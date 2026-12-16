#!/usr/bin/env python3
"""
Call DataForSEO through the DeepSpace CLI, behind the cost gate and ledger.

Every DataForSEO request in claude-seo goes through this script. It checks the
call against the budget in dataforseo_costs.py, runs
`deepspace integrations invoke dataforseo/...`, and logs the real cost that
DeepSpace returns in `data.costUsd` to the same ledger. No DataForSEO login is
needed: usage is billed to the user's DeepSpace account.

Usage:
    python dataforseo_call.py <endpoint> '<json body>' [--items N] [--approved] [--output FILE]

<endpoint> is either
  - a DeepSpace DataForSEO endpoint (serp-google-organic, ranked-keywords,
    backlinks-summary, page-audit, ...), whose body is that endpoint's input
    (see `deepspace integrations info dataforseo/<endpoint>`), or
  - a DataForSEO v3 live path under serp, keywords_data, dataforseo_labs,
    backlinks or ai_optimization (e.g. dataforseo_labs/google/keyword_ideas/live),
    whose body is the single task object. It is sent as dataforseo/query.

Prints {"status": "ok", "endpoint", "cost_usd", "today_total_usd", "result"}.
With --output, the result is written to FILE and left out of stdout.
Exit codes: 0 ok, 1 call failed, 2 blocked by the daily limit or needs the
user's approval (rerun with --approved once the user agrees).
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

COSTS_SCRIPT = Path(__file__).resolve().with_name("dataforseo_costs.py")

# DeepSpace endpoint -> DataForSEO v3 path it calls, so the budget gate and the
# ledger price and group it like the raw path.
DEEPSPACE_ENDPOINTS = {
    "serp-google-organic": "/v3/serp/google/organic/live/advanced",
    "keyword-overview": "/v3/dataforseo_labs/google/keyword_overview/live",
    "search-volume": "/v3/keywords_data/google_ads/search_volume/live",
    "keyword-suggestions": "/v3/dataforseo_labs/google/keyword_suggestions/live",
    "related-keywords": "/v3/dataforseo_labs/google/related_keywords/live",
    "bulk-keyword-difficulty": "/v3/dataforseo_labs/google/bulk_keyword_difficulty/live",
    "ranked-keywords": "/v3/dataforseo_labs/google/ranked_keywords/live",
    "competitors-domain": "/v3/dataforseo_labs/google/competitors_domain/live",
    "domain-rank-overview": "/v3/dataforseo_labs/google/domain_rank_overview/live",
    "backlinks-summary": "/v3/backlinks/summary/live",
    "backlinks-list": "/v3/backlinks/backlinks/live",
    "referring-domains": "/v3/backlinks/referring_domains/live",
    "llm-mentions": "/v3/ai_optimization/llm_mentions/search/live",
    "llm-responses": "/v3/ai_optimization/chat_gpt/llm_responses/live",
    "llm-models": "/v3/ai_optimization/chat_gpt/llm_responses/models",
    "page-audit": "/v3/on_page/instant_pages",
    "site-audit-create": "/v3/on_page/task_post",
    "site-audit-status": "/v3/on_page/summary",
    "site-audit-pages": "/v3/on_page/pages",
}
FREE_ENDPOINTS = {"llm-models", "site-audit-status", "site-audit-pages"}
QUERY_PREFIXES = ("serp/", "keywords_data/", "dataforseo_labs/", "backlinks/", "ai_optimization/")


def resolve(endpoint):
    """Return (DeepSpace target, v3 path for pricing, wrap body as a query task)."""
    if endpoint in DEEPSPACE_ENDPOINTS:
        return f"dataforseo/{endpoint}", DEEPSPACE_ENDPOINTS[endpoint], False
    path = endpoint.strip().strip("/")
    if path.startswith("v3/"):
        path = path[3:]
    if not path.startswith(QUERY_PREFIXES):
        raise SystemExit(json.dumps({
            "status": "error",
            "message": (
                f"'{endpoint}' is neither a DeepSpace DataForSEO endpoint ({', '.join(DEEPSPACE_ENDPOINTS)}) "
                "nor a live path under serp, keywords_data, dataforseo_labs, backlinks or ai_optimization."
            ),
        }))
    return "dataforseo/query", "/v3/" + path, True


def default_items(body):
    """Rows the request asks for, so per-item prices are estimated from the real limit."""
    for key in ("limit", "depth"):
        if isinstance(body.get(key), int):
            return body[key]
    for key in ("keywords", "targets"):
        if isinstance(body.get(key), list):
            return len(body[key])
    return None


def costs(*args):
    out = subprocess.run([sys.executable, str(COSTS_SCRIPT), *args], capture_output=True, text=True)
    try:
        return json.loads(out.stdout)
    except json.JSONDecodeError:
        raise SystemExit(json.dumps({"status": "error", "message": f"dataforseo_costs.py failed: {out.stderr[-500:]}"}))


def invoke(target, body):
    cli = shutil.which("deepspace")
    if not cli:
        raise SystemExit(json.dumps({
            "status": "error",
            "message": "DeepSpace CLI not found. Install and sign in: npm install -g deepspace && deepspace auth login",
        }))
    out = subprocess.run(
        [cli, "integrations", "invoke", target, "--json", "-y", "-d", json.dumps(body)],
        capture_output=True, text=True,
    )
    try:
        return json.loads(out.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "error": (out.stdout + out.stderr)[-800:]}


def main():
    parser = argparse.ArgumentParser(description="Call DataForSEO through DeepSpace with the cost gate")
    parser.add_argument("endpoint", help="DeepSpace endpoint (ranked-keywords) or v3 live path")
    parser.add_argument("body", help="JSON object: the endpoint input, or the task for a v3 path; '-' reads it from stdin")
    parser.add_argument("--items", type=int, help="Rows expected, if not given by limit/depth/keywords")
    parser.add_argument("--approved", action="store_true", help="The user approved this call's estimate")
    parser.add_argument("--output", help="Write the result JSON here instead of stdout")
    args = parser.parse_args()

    body = json.loads(sys.stdin.read() if args.body == "-" else args.body)
    if not isinstance(body, dict):
        raise SystemExit(json.dumps({"status": "error", "message": "body must be a JSON object (one task)"}))
    target, path, wrap = resolve(args.endpoint)

    if args.endpoint not in FREE_ENDPOINTS:
        items = args.items if args.items is not None else default_items(body)
        check = costs("check", path, *(["--items", str(items)] if items is not None else []))
        if check.get("status") == "blocked" or (check.get("status") == "needs_approval" and not args.approved):
            json.dump(check, sys.stdout, indent=2)
            sys.exit(2)

    resp = invoke(target, {"path": path[len("/v3/"):], "task": body} if wrap else body)
    if not resp.get("ok"):
        json.dump({"status": "error", "endpoint": path, "response": resp}, sys.stdout, indent=2)
        sys.exit(1)

    data = resp.get("data") or {}
    cost = float(data.get("costUsd") or 0)
    logged = costs("log", path, str(cost), "--note", "deepspace")
    result = {
        "status": "ok",
        "endpoint": path,
        "cost_usd": cost,
        "today_total_usd": logged.get("today_total_usd"),
    }
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(json.dumps(data.get("result"), indent=2))
        result["output"] = args.output
    else:
        result["result"] = data.get("result")
    json.dump(result, sys.stdout, indent=2)


if __name__ == "__main__":
    main()
