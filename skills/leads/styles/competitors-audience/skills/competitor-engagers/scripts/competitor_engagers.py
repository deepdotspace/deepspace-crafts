#!/usr/bin/env python3
"""Collect the people who react to and comment on competitors' LinkedIn posts, deduplicated into one CSV.

Runs the Apify Actor harvestapi/linkedin-company-posts through DeepSpace
(`deepspace integrations invoke apify/run-actor`, then `apify/get-run`), billed to the DeepSpace account,
so no RapidAPI or Apify key is needed.

usage:
  python competitor_engagers.py --url=attio.com \
      --competitor=https://www.linkedin.com/company/pipedrive/ \
      --competitor=https://www.linkedin.com/company/hubspot/ \
      [--posts=30] [--reactions=50] [--comments=50] [--since=2026-09-15] [--max-usd=5] \
      [--out=~/output/competitor-engagers]

--competitor takes LinkedIn company or profile URLs (repeatable), so employee profiles can be added too.
Writes <out>/<domain>-engagers.csv (one row per person, most engaged first) and <domain>-raw.json.
Standard library only.
"""
import argparse, csv, datetime, json, os, subprocess, sys, time
from collections import defaultdict

ACTOR = "harvestapi/linkedin-company-posts"


def call(target, body):
    r = subprocess.run(["deepspace", "integrations", "invoke", target, "--json", "-y", "-d", json.dumps(body)],
                       capture_output=True, text=True)
    try:
        res = json.loads(r.stdout)
    except ValueError:
        sys.exit(f"{target}: unexpected CLI output: {(r.stdout + r.stderr)[-500:]}")
    if not res.get("ok"):
        sys.exit(f"{target}: {res.get('error')}")
    return res["data"]


def run_actor(actor_input, max_items, max_usd, timeout=1800):
    job = call("apify/run-actor", {"actorId": ACTOR, "input": actor_input, "maxItems": max_items,
                                   "maxTotalChargeUsd": max_usd, "timeout": timeout})["jobId"]
    deadline = time.time() + timeout + 120
    while True:
        time.sleep(6)
        run = call("apify/get-run", {"runId": job})
        if run["status"] not in ("READY", "RUNNING"):
            break
        if time.time() > deadline:
            sys.exit(f"run {job} still {run['status']} after {timeout}s")
    if run["status"] != "SUCCEEDED":
        print(f"warning: run {job} ended {run['status']}: {run.get('statusMessage')}", file=sys.stderr)
    items = list(run.get("items") or [])
    while True:
        page = call("apify/get-run", {"runId": job, "offset": len(items)})
        if not page.get("items"):
            return items, page.get("costUsd", run.get("costUsd", 0))
        items.extend(page["items"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="your company's domain, e.g. attio.com")
    ap.add_argument("--competitor", action="append", required=True, help="LinkedIn company or profile URL")
    ap.add_argument("--posts", type=int, default=30)
    ap.add_argument("--reactions", type=int, default=50)
    ap.add_argument("--comments", type=int, default=50)
    ap.add_argument("--since", default=(datetime.date.today() - datetime.timedelta(days=90)).isoformat())
    ap.add_argument("--max-usd", type=float, default=5)
    ap.add_argument("--out", default="~/output/competitor-engagers")
    a = ap.parse_args()

    domain = a.url.lower().removeprefix("https://").removeprefix("http://").removeprefix("www.").split("/")[0]
    out = os.path.expanduser(a.out)
    os.makedirs(out, exist_ok=True)
    per_target = a.posts * (1 + a.reactions + a.comments)
    items, cost = run_actor({"targetUrls": a.competitor, "maxPosts": a.posts, "postedLimitDate": a.since,
                             "scrapeReactions": a.reactions > 0, "maxReactions": a.reactions,
                             "scrapeComments": a.comments > 0, "maxComments": a.comments},
                            max_items=min(10000, per_target * len(a.competitor)), max_usd=a.max_usd)
    json.dump(items, open(f"{out}/{domain}-raw.json", "w"), indent=1)

    # Who posted each post, so engagers can be tagged by competitor and their staff skipped.
    post_owner = {}
    for it in items:
        if it.get("type") == "post":
            post_owner[it.get("id")] = (it.get("author") or {}).get("name", "")
    skip_words = {domain.split(".")[0]} | {n.lower() for n in post_owner.values() if n}

    people = defaultdict(lambda: {"reactions": 0, "comments": 0, "competitors": set(), "sample_comment": ""})
    for it in items:
        kind, actor = it.get("type"), it.get("actor") or {}
        url = actor.get("linkedinUrl") or ""
        if kind not in ("reaction", "comment") or "/in/" not in url:
            continue  # posts themselves, and company pages that engaged
        position = (actor.get("position") or "").lower()
        if any(f"at {w}" in position or f"@ {w}" in position or f"@{w}" in position for w in skip_words):
            continue  # works at the target or a competitor
        p = people[url.rstrip("/")]
        p["name"], p["position"] = actor.get("name", ""), actor.get("position", "")
        p[kind + "s"] += 1
        owner = post_owner.get(it.get("postId")) or (it.get("query") or {}).get("post", "")
        p["competitors"].add(owner)
        if kind == "comment" and not p["sample_comment"]:
            p["sample_comment"] = (it.get("commentary") or "")[:280]

    rows = sorted(({"name": p["name"], "linkedin_url": url, "position": p["position"],
                    "total_engagements": p["reactions"] + p["comments"], "reactions": p["reactions"],
                    "comments": p["comments"], "competitors": "; ".join(sorted(p["competitors"])),
                    "sample_comment": p["sample_comment"]} for url, p in people.items()),
                  key=lambda r: -r["total_engagements"])
    path = f"{out}/{domain}-engagers.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["name", "linkedin_url", "position", "total_engagements", "reactions",
                                          "comments", "competitors", "sample_comment"])
        w.writeheader(); w.writerows(rows)
    posts = sum(it.get("type") == "post" for it in items)
    print(f"{posts} posts, {len(items) - posts} engagements, {len(rows)} unique people -> {path} (${cost:.4f})")


if __name__ == "__main__":
    main()
