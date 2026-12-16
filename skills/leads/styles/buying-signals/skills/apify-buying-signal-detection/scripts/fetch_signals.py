#!/usr/bin/env python3
"""Run the buying-signal Actors for an ICP config through DeepSpace.

Reads icp.json, decides which Actors to run per the routing tables in
`references/actors.md`, runs each one through the DeepSpace CLI
(`apify/run-actor`, then `apify/get-run`), and writes every run's dataset
items to `<campaign_dir>/.<campaign_name>.signals.json`. `aggregate.py`
reads that file.

DeepSpace runs Actors on demand; it has no saved Apify Tasks or Schedules.
To make the pipeline recurring, schedule this script and `aggregate.py`
together on your own runner (see SKILL.md, Step 4).

Weekly idempotent: if the signals file was fetched in the current ISO week,
exits early without starting any run unless --force is passed.

Usage:
    python fetch_signals.py --config icp.json [--dry-run] [--force]
                                              [--max-items N] [--max-charge-usd X]

Requires: Python 3.10+ and a logged-in DeepSpace CLI
(`npm install -g deepspace && deepspace auth login`).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from deepspace_apify import RunIncomplete, start_actor, wait_run

DEFAULT_MAX_CHARGE_USD = 2.0

COUNTRY_NAMES = {
    "US": "United States", "GB": "United Kingdom", "IN": "India", "CA": "Canada",
    "DE": "Germany", "AT": "Austria", "BE": "Belgium", "FR": "France",
    "AU": "Australia", "NZ": "New Zealand", "IE": "Ireland", "ES": "Spain",
    "IT": "Italy", "NL": "Netherlands", "PL": "Poland", "SE": "Sweden",
}


# ------------------------------ Actor routing ------------------------------

def pick_actors(icp: dict, max_items: int | None = None) -> list[dict]:
    """Return [{actor_id, signal_type, input, max_items}] based on ICP signals + geo.

    `max_items` (or `max_items_per_actor` in the ICP) lowers every Actor's
    result cap; each pick's own default is the ceiling.
    """
    limit = max_items or icp.get("max_items_per_actor")

    def cap(default: int) -> int:
        return min(default, limit) if limit else default

    signals = set(icp.get("signals", []))
    geo = {g.upper() for g in icp.get("geo", [])}
    kws = icp.get("industry_keywords", [])
    persona = icp.get("persona", {})
    fund_cfg = icp.get("funding", {})
    li_cfg = icp.get("linkedin_content", {})

    picks: list[dict] = []

    if "jobs" in signals:
        titles = persona.get("titles") or kws
        # LinkedIn Jobs: lntb/... is PPE ($1/1k) and accepts arrays of titles + locations natively,
        # so a multi-title ICP does not get collapsed to titles[0].
        job_locations = [COUNTRY_NAMES.get(g, g) for g in sorted(geo)] if geo else ["United States"]
        picks.append({
            "actor_id": "lntb/linkedin-jobs-scraper---multiple-titles-locations-in-one",
            "signal_type": "jobs",
            "input": {
                "jobTitles": list(titles) if titles else [],
                "jobLocations": job_locations,
                "totalRows": cap(200),
            },
        })
        # johnvc/Google-Jobs-Scraper wants lowercase ISO codes with `uk` (not `gb`),
        # and rejects anything outside its own enum — an ICP targeting BE/NL/PL
        # would otherwise fail the run with `invalid-input`. Pick the first
        # geo the Actor actually supports; if none match, omit `country` and let
        # Google aggregate globally (the field is optional).
        _gjs_geo = {"GB": "uk"}
        _gjs_supported = {"us", "ca", "uk", "de", "fr", "au", "jp", "in", "br", "mx"}
        gjs_country = next(
            (c for c in (_gjs_geo.get(g, g.lower()) for g in sorted(geo)) if c in _gjs_supported),
            None,
        )
        gjs_input = {
            "query": titles[0] if titles else "",
            "location": ", ".join(sorted(geo)) if geo else "",
            "num_results": max(10, cap(200)),  # the Actor rejects < 10
        }
        if gjs_country:
            gjs_input["country"] = gjs_country
        picks.append({
            "actor_id": "johnvc/Google-Jobs-Scraper",
            "signal_type": "jobs",
            "input": gjs_input,
        })
        if geo & {"US", "GB", "IN", "CA"}:
            # borderline/indeed-scraper: lowercase codes, `uk` (not `gb`).
            _indeed_geo = {"GB": "uk"}
            indeed_country_raw = sorted(list(geo & {"US", "GB", "IN", "CA"}))[0]
            indeed_country = _indeed_geo.get(indeed_country_raw, indeed_country_raw.lower())
            picks.append({
                "actor_id": "borderline/indeed-scraper",
                "signal_type": "jobs",
                "input": {
                    "query": titles[0] if titles else "",
                    "country": indeed_country,
                    "maxRows": cap(200),
                },
            })
        if geo & {"DE", "AT", "BE"}:
            picks.append({
                "actor_id": "memo23/stepstone-search-cheerio-ppr",
                "signal_type": "jobs",
                "input": {"searchTerms": titles, "maxItems": cap(200)},
            })
        if geo & {"AU", "NZ"}:
            picks.append({
                "actor_id": "blackfalcondata/seek-scraper",
                "signal_type": "jobs",
                "input": {"searchTerms": titles, "maxItems": cap(200)},
            })
        if "FR" in geo:
            picks.append({
                "actor_id": "dltik/francetravail-scraper",
                "signal_type": "jobs",
                "input": {"searchTerms": titles, "maxItems": cap(200)},
            })

    if "funding" in signals:
        # nexgendata: `mode`, `searchQuery` (string), `daysBack`, `maxResults`.
        max_days = fund_cfg.get("max_days_since_announcement", 90)
        picks.append({
            "actor_id": "nexgendata/startup-funding-tracker",
            "signal_type": "funding",
            "input": {
                "mode": "all_sources",
                "searchQuery": " ".join(kws) if kws else "",
                "daysBack": max_days,
                "maxResults": cap(300),
            },
        })
        # memo23/crunchbase-scraper: Funding Rounds mode serves round rows
        # (amount, type, announcement date, funded company) filtered by
        # Crunchbase industry names and round types.
        cb_input = {
            "roundsDatabase": True,
            "announcedAfter": (datetime.now(timezone.utc) - timedelta(days=max_days)).strftime("%Y-%m-%d"),
            "maxItems": cap(300),
        }
        if kws:
            cb_input["roundIndustry"] = ", ".join(kws)
        if fund_cfg.get("stages"):
            cb_input["roundType"] = ",".join(fund_cfg["stages"])
        if geo:
            cb_input["roundCountry"] = ", ".join(COUNTRY_NAMES.get(g, g) for g in sorted(geo))
        picks.append({
            "actor_id": "memo23/crunchbase-scraper",
            "signal_type": "funding",
            "input": cb_input,
        })
        # signalbase/signalbase-api: one endpoint per `signalType`; `search` is
        # free text across company name and industry; `limit` caps rows.
        preset = next((p for d, p in ((7, "last_7d"), (14, "last_14d"), (30, "last_30d"),
                                       (60, "last_60d"), (90, "last_90d")) if max_days <= d), "last_6m")
        picks.append({
            "actor_id": "signalbase/signalbase-api",
            "signal_type": "funding",
            "input": {"signalType": "funding", "search": kws[0] if kws else "",
                      "date_preset": preset, "limit": cap(100)},
        })
        if "FR" in geo:
            picks.append({
                "actor_id": "advantageous_subcontra/maddyness-french-startup-fundraising-database",
                "signal_type": "funding",
                "input": {"maxItems": cap(200)},
            })

    if "linkedin_content" in signals:
        # harvestapi/linkedin-post-search: `searchQueries` (array), `maxPosts`, `sortBy`, `postedLimit`.
        posted_within = li_cfg.get("posted_within_days", 14)
        posted_limit = "24h" if posted_within <= 1 else ("week" if posted_within <= 7 else "month")
        picks.append({
            "actor_id": "harvestapi/linkedin-post-search",
            "signal_type": "linkedin_content",
            "input": {
                "searchQueries": li_cfg.get("search_terms", kws),
                "maxPosts": cap(500),
                "sortBy": "date",
                "postedLimit": posted_limit,
                "scrapeReactions": False,
            },
        })

    return picks


# ------------------------------ runs ------------------------------

def signals_path(campaign_dir: Path, campaign: str) -> Path:
    return campaign_dir / f".{campaign}.signals.json"


def fetched_this_week(path: Path) -> str | None:
    """Return the file's fetched_at if it falls in the current ISO week."""
    if not path.exists():
        return None
    stamp = json.loads(path.read_text(encoding="utf-8")).get("fetched_at", "")
    try:
        dt = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return stamp if dt.isocalendar()[:2] == datetime.now(timezone.utc).isocalendar()[:2] else None


# ------------------------------ main ------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--dry-run", action="store_true", help="Print the pick list and payloads; start no runs")
    ap.add_argument("--force", action="store_true", help="Bypass the weekly idempotency guard")
    ap.add_argument("--max-items", type=int, help="Cap results per Actor (overrides max_items_per_actor)")
    ap.add_argument("--max-charge-usd", type=float, help="Spend cap per Actor run (default from ICP or 2.0)")
    args = ap.parse_args()

    config_path = Path(args.config).resolve()
    icp = json.loads(config_path.read_text(encoding="utf-8"))
    campaign = icp["campaign_name"]
    out_path = signals_path(config_path.parent, campaign)
    max_charge = args.max_charge_usd or icp.get("max_charge_usd_per_actor", DEFAULT_MAX_CHARGE_USD)

    picks = pick_actors(icp, args.max_items)
    if not picks:
        print("error: no Actors matched the ICP (empty signals or unsupported geo)", file=sys.stderr)
        return 2

    print(f"Will run {len(picks)} Actors for campaign '{campaign}' (cap ${max_charge} each):")
    for p in picks:
        print(f"  - {p['signal_type']:>18s}  ← {p['actor_id']}")
    if args.dry_run:
        for p in picks:
            print(f"\n{p['actor_id']}:\n{json.dumps(p['input'], indent=2)}")
        print("(dry-run: no runs started)")
        return 0

    last = fetched_this_week(out_path)
    if last and not args.force:
        print(f"skipped: already fetched this week (fetched_at={last})")
        return 0

    # Start every run first, then wait, so the Actors run in parallel.
    runs: list[dict] = []
    for p in picks:
        run = {"actor_id": p["actor_id"], "signal_type": p["signal_type"], "input": p["input"]}
        try:
            run["run_id"] = start_actor(p["actor_id"], p["input"], max_charge_usd=max_charge, timeout=1800)
        except Exception as exc:
            run["error"] = str(exc)
            print(f"  ! failed to start {p['actor_id']}: {exc}", file=sys.stderr)
        runs.append(run)

    total_cost = 0.0
    for run in runs:
        if "run_id" not in run:
            run["items"] = []
            continue
        try:
            run["items"], run["cost_usd"] = wait_run(run["run_id"], timeout=1800)
            total_cost += run["cost_usd"]
            print(f"  ok  {run['actor_id']}  →  {len(run['items'])} items, ${run['cost_usd']:.4f}")
        except RunIncomplete as exc:  # keep what was already paid for
            run["items"], run["cost_usd"], run["error"] = exc.items, exc.cost_usd, str(exc)
            total_cost += exc.cost_usd
            print(f"  ! {exc}; kept {len(exc.items)} items, ${exc.cost_usd:.4f}", file=sys.stderr)
        except Exception as exc:
            run["items"], run["error"] = [], str(exc)
            print(f"  ! {run['actor_id']} failed: {exc}", file=sys.stderr)

    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out_path.write_text(json.dumps({"fetched_at": fetched_at, "runs": runs}, indent=2), encoding="utf-8")
    print(f"wrote {sum(len(r['items']) for r in runs)} items from {len(runs)} runs → {out_path} (total ${total_cost:.4f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
