---
name: apify-buying-signal-detection
description: Set up a recurring buying-signal detection pipeline that finds companies showing buying intent across three signal types — job postings (hiring for the persona), fundraising events (recent raises), and LinkedIn content (pain-point posts, hiring announcements) — then aggregates results into a deduplicated leads.csv with the signal source, evidence URL, and detection timestamp per row. Two-stage pipeline — fetch_signals.py runs the Actors through DeepSpace, aggregate.py normalizes, deduplicates against a blacklist, and appends new leads with a weekly-idempotent guard; one weekly scheduled job runs both. Use when the user says "find companies with buying signals", "detect intent signals for outbound", "set up a weekly lead pipeline", "monitor hiring signals for lead gen", "track startup funding leads", "find LinkedIn buying signals", "schedule Apify Actors for prospecting", "build a signals-based lead list", or "set up buying-intent monitoring for my ICP".
author: Fabian Maume
author_url: https://github.com/fmaume
metadata:
  keywords: "buying-signals, intent-data, lead-generation, outbound, prospecting, hiring-signals, funding-signals, linkedin-signals, sales-triggers, icp, scheduled-pipeline, b2b"
---

# Buying-Signal Detection

Turn an ICP description into a recurring pipeline that surfaces companies showing buying intent across three signal types — job postings, fundraising events, and LinkedIn content — and appends them to a single deduplicated `leads.csv` you can pipe straight into your CRM.

## What this skill does (and what it deliberately does not)

This skill **sets up and runs** a recurring workflow. It does not draft cold emails, score leads by fit, or push rows into a CRM. Its output is a clean, evidence-linked `leads.csv` — the *input* to whatever outreach process you already have. Cold outreach drafting for these leads is deliberately a separate concern (that's what `apify-link-prospecting-outreach` and similar skills exist for).

Three design commitments worth knowing before you start:

1. **Fetching and aggregating are separate steps.** `fetch_signals.py` runs the Actors through DeepSpace and saves their raw items next to `icp.json`; `aggregate.py` turns those items into leads. You can re-run the aggregation (new blacklist, tighter filters) without paying for the Actors again. One scheduled job runs both, which is what makes the pipeline actually recurring, not just "you have to remember to trigger it." DeepSpace runs Actors on demand and has no saved Apify Tasks or Schedules, so the schedule lives on your side (Step 4).
2. **Weekly idempotency is enforced at both steps.** If the signals were already fetched this ISO week, `fetch_signals.py` exits before starting any run; if the leads CSV already has an entry from the current ISO week, `aggregate.py` exits early too. The schedule can fire more often than weekly (safety net) without cost impact.
3. **First-seen wins on dedup.** A lead surfaced by the jobs signal on Monday stays a jobs-signal lead even if the same company shows up in the funding feed on Wednesday. The signal that first surfaced a company is the more useful one.

## Before you start

This skill runs its Apify Actors through DeepSpace, so you need no Apify account, token or MCP server. Check that the DeepSpace CLI is installed and logged in:

    deepspace auth whoami

If that fails, ask the user to run:

    npm install -g deepspace
    deepspace auth login

Actor usage is billed to their DeepSpace account at Apify's cost. The scripts start each run and poll it until it finishes (see "Running an Actor" below for the raw commands).

You also need:

- Python 3.10+ (for `scripts/fetch_signals.py` and `scripts/aggregate.py`; stdlib only — they call the `deepspace` CLI as a subprocess, via `scripts/deepspace_apify.py`)
- Optional: a way to run the pipeline on a schedule — the local `scheduled-tasks` MCP is the recommended path when you're on Claude Code; cron or Task Scheduler work too if you'd rather run it headlessly

### Running an Actor

    deepspace integrations invoke apify/run-actor --json -y -f - <<'JSON'
    {"actorId":"<user>/<actor>","input":{...},"maxItems":50,"maxTotalChargeUsd":2,"timeout":600}
    JSON
    # -> {"ok":true,"data":{"jobId":"..."}}
    deepspace integrations invoke apify/get-run --json -y -d '{"runId":"<jobId>","offset":0}'
    # poll every ~6 s until data.status is SUCCEEDED (or FAILED / ABORTED / TIMED-OUT); stop after the run's timeout plus 2 minutes and report the jobId instead of starting a new run.
    # data.items holds the dataset items, data.costUsd the run's cost. If you got a full page,
    # call again with offset = items so far until a page comes back empty.

- `maxTotalChargeUsd` caps what the run may spend (max 25). `fetch_signals.py` sets it per Actor from `max_charge_usd_per_actor` in the ICP (default 2).
- `apify/get-actor` `{"actorId":"..."}` (free) returns the Actor's input schema and pricing. `apify/search-actors` `{"search":"...","limit":10}` (free) searches the Apify Store.

## Workflow

Copy this checklist and mark items done:

```
Task Progress:
- [ ] Step 1: Collect ICP inputs (block on these)
- [ ] Step 2: Write icp.json + blacklist.csv (if any)
- [ ] Step 3: Preview and run the Actors (fetch_signals.py)
- [ ] Step 4: Register the weekly schedule
- [ ] Step 5: First manual run of aggregate.py — sanity check the output
```

### Step 1: Collect ICP inputs (block on these)

Ask the user for all of the following before writing any file. The fetch script needs every field to route correctly, and a week of runs on a wrong ICP is wasted spend — worse than asking once.

1. **Campaign name** — a short slug (lowercase, dashes). Names the raw-signals file (`.<campaign-name>.signals.json`) next to `icp.json`. If the user already runs multiple campaigns, prevent collisions upfront.
2. **Signals to track** — subset of `["jobs", "funding", "linkedin_content"]`. Rarely will a campaign want only one; the strength of the workflow is the intersection of signals per company. Recommend all three unless there's a specific cost concern.
3. **Geo (ISO country codes)** — uppercase two-letter codes. Drives regional Actor routing (Stepstone for DE/AT/BE, Seek for AU/NZ, France Travail for FR, Maddyness for FR-funding). Global campaigns should list every country the user actually sells into — passing `["US", "GB", "DE", "FR", "AU"]` will fan out to five regional job Actors, which is 5× the weekly cost. See [`references/gotchas.md`](references/gotchas.md#cost-guardrails).
4. **Industry keywords** — the category descriptor. Passed to funding trackers as `industry`, to LinkedIn as `keywords` when no explicit content search terms are provided, and to job scrapers as a fallback when no persona titles are given.
5. **Persona (if jobs signal enabled)** — job titles the ICP hires for. Concrete titles beat categories: `"Account Executive"`, `"SDR"`, `"BDR"` are hits; `"sales"` is noise. Optional seniority (`entry`, `mid`, `senior`, `manager`, `director`, `vp`, `cxo`) and company-size bands (`"11-50"`, etc.) get applied post-hoc in the aggregator.
6. **Funding config (if funding signal enabled)** — stages (`seed`, `series_a`, `series_b`, etc.) and `max_days_since_announcement` (default 90). Fresh cash → open budget → tighter window is better.
7. **LinkedIn content config (if linkedin_content signal enabled)** — search phrases. This is the biggest quality lever; broad terms (`"sales"`) waste budget. Specific pain-point phrases beat category names — see [`references/actors.md`](references/actors.md#linkedin-search-phrase-design). Plus `min_reactions` (default 5) and `posted_within_days` (default 14) for post-filtering.
8. **Where to store leads** — path to a CSV file. Default `./leads.csv` inside the campaign directory. This file is the pipeline's memory across runs; keep it under version control (or at least back it up) so the dedup guard survives disk resets.
9. **Blacklist CSV path** — optional. CSV with columns `domain,company,reason`. Rows matching either the exact domain or the normalized company name get dropped before append. If the user doesn't have one, ask if they want to start with obvious exclusions (existing customers, their own domain, top competitors).
10. **Schedule** — `cron` for the weekly job that runs fetch + aggregate. Default: `0 6 * * 1` (Monday 06:00 UTC).
11. **Spend caps** — `max_charge_usd_per_actor` (default 2) caps each Actor run; `max_items_per_actor` (optional) lowers every Actor's result cap. Start low while calibrating.

The full schema is documented in [`references/icp-config-schema.md`](references/icp-config-schema.md). A worked example lives at [`examples/icp.example.json`](examples/icp.example.json).

### Step 2: Write `icp.json` and `blacklist.csv`

Write the campaign directory contents:

```
<campaign-dir>/
  icp.json           ← the config from Step 1
  blacklist.csv      ← optional; columns: domain,company,reason
  leads.csv          ← created empty; the aggregator will populate it
```

Start `leads.csv` with just the header row (schema in [`references/csv-schema.md`](references/csv-schema.md)) so the aggregator doesn't have to handle a missing-file case on first run:

```
detected_at,company,domain,signal_type,signal_detail,signal_source_actor,signal_date,evidence_url,geo,notes
```

### Step 3: Preview and run the Actors

Preview the pick list and payloads first — no runs, no cost. Always do this once when authoring a new campaign:

```bash
python ${CLAUDE_PLUGIN_ROOT}/scripts/fetch_signals.py --config ./icp.json --dry-run
```

Sanity-check two things:

1. **The right Actors were picked** — the regional ones (Stepstone / Seek / France Travail / Maddyness) fire only for the intended geos. If you see Seek but no ANZ country in the ICP, something's off.
2. **The input payloads look right** — keywords, titles and stages should be populated from the ICP; nothing should be `null`.

If anything looks wrong, edit `icp.json` and preview again. Then run it:

```bash
python ${CLAUDE_PLUGIN_ROOT}/scripts/fetch_signals.py --config ./icp.json
```

What this does:
- Reads `icp.json` and picks Actors per the routing tables in [`references/actors.md`](references/actors.md) — global Actors always, plus regional Actors matching the geo list.
- Starts every pick through DeepSpace (`apify/run-actor`) in parallel, polls each run (`apify/get-run`), and prints items and cost per Actor.
- Writes `<campaign-dir>/.<campaign-name>.signals.json` with each run's Actor, run id, cost and dataset items. `aggregate.py` reads this file.

Useful flags:
- `--max-items N` — cap results per Actor for this run (try `--max-items 5` for a cheap first pass).
- `--max-charge-usd X` — spend cap per Actor run.
- `--force` — re-fetch even if the signals were already fetched this ISO week.

### Step 4: Register the weekly schedule

Register a scheduled job that runs fetch, then aggregate, on the campaign's `schedule.cron`. Pick whichever runner matches your environment. The runner needs a logged-in `deepspace` CLI.

**Option A — `scheduled-tasks` MCP inside Claude Code.** The MCP exposes `mcp__scheduled-tasks__create_scheduled_task`. The concrete call to make:

```json
{
  "name": "<campaign-name>-signals",
  "cron_expression": "<value of schedule.cron from icp.json>",
  "timezone": "UTC",
  "prompt": "Run the buying-signal pipeline. Execute exactly: python ${CLAUDE_PLUGIN_ROOT}/scripts/fetch_signals.py --config /abs/path/to/icp.json && python ${CLAUDE_PLUGIN_ROOT}/scripts/aggregate.py --config /abs/path/to/icp.json. Requires a logged-in deepspace CLI. On non-zero exit, surface the stderr in the notification body — do not attempt to reinterpret the error."
}
```

Substitute the real values for `<campaign-name>` and `/abs/path/to/icp.json` before making the call. Verify the task landed with `mcp__scheduled-tasks__list_scheduled_tasks` and confirm the cron matches `icp.json`.

**Option B — headless cron / Task Scheduler.** Add a plain OS-level scheduler entry on a machine where `deepspace auth login` has been run:

```bash
# Linux crontab entry
0 6 * * 1 cd /path/to/scripts && python fetch_signals.py --config /path/to/icp.json && python aggregate.py --config /path/to/icp.json >> /path/to/signals.log 2>&1
```

Either runner is safe to invoke more often than weekly — the weekly-idempotency guards skip runs that already happened this week. Use `--force` only during calibration.

### Step 5: First manual run of `aggregate.py`

Before waiting for the schedule to fire, run once manually (after Step 3) to confirm the wiring. This also seeds `leads.csv` so the week-guard has something to compare against next week:

```bash
python ${CLAUDE_PLUGIN_ROOT}/scripts/aggregate.py --config ./icp.json
```

Expected output shape:

```
{
  "summary": {
    "appended": 47,
    "fetched_by_signal": {"jobs": 320, "funding": 88, "linkedin_content": 210},
    "dropped": {"blacklist": 2, "dup_domain": 156, "dup_url": 401, "post_filter": 12, "unmappable": 0, "linkedin_no_domain": 8},
    "linkedin_profile_lookups": 142,
    "linkedin_profile_resolved": 134,
    "linkedin_company_lookups": 118,
    "linkedin_company_resolved": 112,
    "linkedin_domain_resolved": 128,
    "enrichment_cost_usd": 1.29
  }
}
wrote 47 new rows to /abs/path/to/leads.csv
```

The `linkedin_*_lookups` / `linkedin_*_resolved` counters report each hop of
the LinkedIn author-domain enrichment chain (see below). `linkedin_domain_resolved`
is the count of LinkedIn rows whose `domain` column was successfully filled in.
`linkedin_no_domain` is the number of LinkedIn rows dropped because the chain
couldn't resolve a domain — those rows cannot be blacklisted or deduped safely.
`enrichment_cost_usd` is what the on-demand enrichment Actors cost this run.

If `fetched_by_signal` is all zeros, check the `fetch_signals.py` output: every Actor may have returned zero items or failed (the error is recorded per run in `.<campaign-name>.signals.json`).

Use `--dry-run` to see what would be appended without touching the CSV, and `--force` to bypass the weekly guard during calibration.

## Actor routing

The full catalog with per-signal PICK rules lives in [`references/actors.md`](references/actors.md). Condensed summary:

| Signal | Global default | Regional additions |
|---|---|---|
| Jobs | `bebity/linkedin-jobs-scraper`, `johnvc/google-jobs-scraper` | Indeed (US/GB/IN/CA), Stepstone (DE/AT/BE), Seek (AU/NZ), France Travail (FR) |
| Funding | `nexgendata/startup-funding-tracker`, `memo23/crunchbase-scraper`, `signalbase/signalbase-api` | Maddyness (FR) |
| LinkedIn content | `harvestapi/linkedin-post-search` (no cookies, $2/1k posts) | Deep-scrape fallback: `curious_coder/linkedin-post-search-scraper` (cookie required) |
| LinkedIn author → company domain (enrichment, called on-demand from `aggregate.py`) | `harvestapi/linkedin-profile-scraper` ($4/1k profiles) **+** `harvestapi/linkedin-company` (per-lookup) — two hops | none — profile URL and company LinkedIn URL are the primary keys |

The routing logic in `fetch_signals.py::pick_actors` mirrors this table — if you edit one, edit the other.

### Why the LinkedIn enrichment runs on-demand, not scheduled — and why it's a two-hop chain

`harvestapi/linkedin-post-search` returns the author's name and headline but not the employer's website. Without a domain, the aggregator cannot check the blacklist or dedup against previously seen companies for this signal — meaning blacklisted competitors could slip in via LinkedIn posts.

Resolving that domain takes **two additional Actor calls**, chained inside `aggregate.py::enrich_linkedin_domains`:

1. **`harvestapi/linkedin-profile-scraper`** on the deduplicated set of author profile URLs whose post rows came back without a domain. Returns `currentPosition[0].companyLinkedinUrl` and `companyName` — but *not* the company website. Input: `{profileScraperMode: "Profile details no email ($4 per 1k)", urls: [...]}`.
2. **`harvestapi/linkedin-company`** on the deduplicated set of company LinkedIn URLs returned by step 1. Returns `website`. Input: `{companies: [...]}`.

The chain is the aggregator's only Actor call path — all other data comes from the runs `fetch_signals.py` saved. It's the deliberate exception because both enrichment inputs (author profile URLs, then company URLs) can only be known *after* the previous hop's dataset is read.

**Cost.**
- Profile scraping: $4 per 1000 profiles (chose the "no email" tier — email lookup isn't needed for domain resolution)
- Company scraping: pay-per-event on `harvestapi/linkedin-company`
- Combined effect: for a campaign of 500 LinkedIn posts averaging 3 posts/author, expect ~170 profile lookups + ~150 company lookups (many authors work at the same company)

Three knobs bound the cost:
- Canonical profile URL dedup — N posts by the same author cost one profile lookup (`canonical_linkedin_profile_url` strips `?miniProfileUrn=…` so the same author across sample posts collapses to one key)
- Company-URL dedup at the company-scraper hop — N authors at the same company cost one company lookup
- The whole pass is skipped entirely when every LinkedIn row already has a domain

## Calling Actors by hand

`fetch_signals.py` and `aggregate.py` call Actors through `scripts/deepspace_apify.py`. To trigger one manually during troubleshooting, use the raw commands in "Running an Actor" above, for example to fetch an Actor's input schema when you're deciding whether to add it to the routing table:

    deepspace integrations invoke apify/get-actor --json -y -d '{"actorId":"<actor-id>"}'

## Troubleshooting

| Error / symptom | What to do |
|---|---|
| `apify/run-actor failed` / not logged in | Run `deepspace auth whoami`; if it fails, `deepspace auth login`. |
| `no signal runs for campaign '<name>'` | You ran `aggregate.py` before `fetch_signals.py`. Run the fetch first — it writes the file the aggregator needs. |
| `skipped: already fetched this week` on a legitimate re-run | Pass `--force` to `fetch_signals.py`. |
| `skipped: already run this week` on a legitimate re-run | Pass `--force`. The guard preserves the week's entries and dedupes on top; it does not overwrite. |
| `aggregate.py` reports `"fetched_by_signal": {"jobs": 0}` | The Actor ran but returned zero items, or failed (see its `error` in `.<campaign-name>.signals.json`). Check the input against `apify/get-actor` for schema errors (wrong keyword format, unsupported country code). Post-fix, re-run `fetch_signals.py --force` and re-aggregate. |
| No data ever lands | Your scheduled job isn't firing, or its machine isn't logged in to DeepSpace. Run the two commands by hand from the same environment. |
| Costs higher than expected | See [`references/gotchas.md#cost-guardrails`](references/gotchas.md#cost-guardrails). Most common cause: broad LinkedIn search terms multiplying `harvestapi/linkedin-post-search` cost. Second-most-common: adding all regional job Actors when the ICP only really sells into two countries. |
| Reposts inflate LinkedIn signal counts | The aggregator strips `trackingId` and `utm_*` query params to canonicalize URLs before dedup, but LinkedIn's URL scheme changes periodically. If you see the same post appearing twice, check whether the URLs differ only in a param not in the strip list and add it to `strip_tracking()` in `aggregate.py`. |
| Duplicate leads after a company rebrand | Dedup is `domain`-first. If a company changes domains, the aggregator treats it as a new lead. Manual reconciliation only — no automatic fix. |
| Multiple machines writing the same `leads.csv` | Not supported. Single-writer assumption. Put the CSV behind a locking layer (Google Sheets export, `flock`, etc.) or partition per machine. |
