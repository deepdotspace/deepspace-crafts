---
name: apify-ads-intelligence
description: Research, spy on, and analyze ads across Meta (Facebook & Instagram), Google (Ads Transparency Center + paid search results), TikTok (Ads Library + Creative Center), LinkedIn Ad Library, and X (Twitter — promoted tweets, best-effort) using Apify Actors. Use when user asks about competitor ads, ad library research, winning creatives, ad copy analysis, landing page audits from ads, cross-platform ad audits, brand transparency checks, or any task involving paid ad creatives, advertiser data, or ad targeting from public ad libraries.
author: Sameh Jarour
author_url: https://github.com/samehjarour
metadata:
  keywords: "ads, advertising, competitor-ads, ad-library, creative-research, transparency, facebook, instagram, google, tiktok, linkedin, x, twitter, promoted-tweets"
---

# Ads Intelligence Cluster

Answer natural language questions about ads, ad libraries, and competitor advertising activity by routing to the right Apify Actor and delivering a synthesized answer.

## Before you start

This skill runs its Apify Actors through DeepSpace, so you need no Apify account, token or MCP server. Check that the DeepSpace CLI is installed and logged in:

    deepspace auth whoami

If that fails, ask the user to run:

    npm install -g deepspace
    deepspace auth login

Actor usage is billed to their DeepSpace account at Apify's cost. Each command below starts a run and returns a `jobId`; poll it until it finishes (see "Running an Actor"). `jq` is handy for filtering saved results (`brew install jq` on macOS, `apt install jq` on Linux).

### Running an Actor

    deepspace integrations invoke apify/run-actor --json -y -f - <<'JSON'
    {"actorId":"apify/facebook-ads-scraper","input":{"startUrls":[{"url":"https://www.facebook.com/NotionHQ"}],"resultsLimit":30,"activeStatus":"active"},"maxItems":30,"maxTotalChargeUsd":1,"timeout":600}
    JSON
    # -> {"ok":true,"data":{"jobId":"..."}}
    deepspace integrations invoke apify/get-run --json -y -d '{"runId":"<jobId>","offset":0}'
    # poll every ~6 s until data.status is SUCCEEDED (or FAILED / ABORTED / TIMED-OUT); stop after the run's timeout plus 2 minutes and report the jobId instead of starting a new run.
    # data.items holds the dataset items, data.costUsd the run's cost. If you got a full page,
    # call again with offset = items so far until a page comes back empty.

- `maxTotalChargeUsd` caps what the run may spend (max 25). Some Actors need a minimum; `apify/get-actor` shows it as `pricing.minimalMaxTotalChargeUsd`.
- `maxItems` caps results for pay-per-result Actors. Keep the Actor's own limit field (`resultsLimit`, `maxAds`, `maxItems`, ...) in `input` too.
- `apify/get-actor` `{"actorId":"..."}` (free) returns the Actor's input schema and pricing. `apify/search-actors` `{"search":"...","limit":10}` (free) searches the Apify Store.

## Note on platform coverage

- **Meta, Google, TikTok, LinkedIn**: real public ad libraries with rich data (creatives, targeting, dates, reach where disclosed).
- **X (Twitter)**: no public ad library exists. Coverage is a **best-effort workaround** that scrapes a brand's tweets and flags items with non-empty `card` field or `source` containing "Ads" as likely promoted. Always include the caveat in synthesis output.

## Note on overlap with `apify-ecommerce`

That skill has an `ads-intelligence` intent that routes to `apify/facebook-ads-scraper` for shallow Meta-ad lookups. This skill is the deep dive across all five platforms. If you only need Meta ads as a side detail of an ecommerce question, stay in `apify-ecommerce`. If ads are the main task, use this skill.

## Workflow

Copy this checklist and track progress:

```
Task Progress:
- [ ] Step 1: Detect intent and select Actor(s)
- [ ] Step 2: Fetch Actor schema
- [ ] Step 3: Ask user preferences (output format, result count, country)
- [ ] Step 4: Run the Actor (or Actors in parallel for cross-platform-audit) and fetch results
- [ ] Step 5: Synthesize a direct answer (not a data dump)
```

### Step 1: Detect Intent and Select Actor

Classify the user's message into an intent, then pick the right Actor.

**Intent signals:**

| Signals in user message | Intent |
|-------------------------|--------|
| "what ads is X running", "competitor [brand] ads", "[brand] FB/Google/TikTok/LinkedIn/X/Twitter ads", "show ads from [page]", "promoted tweets from [brand]" | `competitor-ads` |
| "ads about [topic]", "find [keyword] ads", "ads for [vertical]", "fitness/fintech/saas ads" | `keyword-ads` |
| "trending ads", "winning ads", "top ads", "best performing", "long-running ads", "creative inspiration" | `top-creatives` |
| "where do these ads go", "landing pages from ads", "click destinations", "ad funnels" | `landing-page-audit` |
| "compare X's ads across platforms", "all ads from [brand]", "cross-platform ad audit" | `cross-platform-audit` |

If multiple intents detected, ask: *"Do you want [intent A] or [intent B]?"*

**Actor routing — always try Primary first, switch to Fallback only if it fails or returns 0 results:**

| Intent | Platform | Primary Actor | Fallback Actor |
|--------|----------|---------------|----------------|
| `competitor-ads` | Meta (FB/IG) | `apify/facebook-ads-scraper` | `brilliant_gum/facebook-ads-library-scraper` |
| `competitor-ads` | Google | `dz_omar/google-ads-scraper` | `solidcode/ads-transparency-scraper` |
| `competitor-ads` | TikTok | `data_xplorer/tiktok-ads-library-fast` (`queryType: "2"`, advertiser name) | `data_xplorer/tiktok-ads-library-fast` (`queryType: "1"`, keyword) + filter by `Advertiser Name` |
| `competitor-ads` | LinkedIn | `silva95gustavo/linkedin-ad-library-scraper` | `dz_omar/linkedin-ads-scraper` |
| `competitor-ads` | X (workaround) | `apidojo/twitter-scraper-lite` (`twitterHandles: [<brand>]`) + heuristic filter | `apidojo/tweet-scraper` |
| `keyword-ads` | Meta | `brilliant_gum/facebook-ads-library-scraper` | `apify/facebook-ads-scraper` |
| `keyword-ads` | Google | `apify/google-search-scraper` (`focusOnPaidAds: true`) | — |
| `keyword-ads` | TikTok | `data_xplorer/tiktok-ads-library-fast` (`queryType: "1"`) | — |
| `keyword-ads` | LinkedIn | `silva95gustavo/linkedin-ad-library-scraper` | — |
| `keyword-ads` | X (workaround) | `apidojo/twitter-scraper-lite` (`searchTerms: [<keyword>]`) + heuristic filter | `apidojo/tweet-scraper` |
| `top-creatives` | Meta | `brilliant_gum/facebook-ads-library-scraper` (rank by `daysRunning`) | — |
| `top-creatives` | TikTok | `burbn/tiktok-top-ads-spy` (sort by CTR / impressions / likes) | `fetch_cat/tiktok-ads-library-scraper` (Creative Center, `sortBy: "ctr"`) |
| `top-creatives` | Google | n/a — fall back to `competitor-ads` route, filter to active ads | — |
| `top-creatives` | LinkedIn | n/a — fall back to `competitor-ads` route, rank by `impressionsPerCountry` reach | — |
| `top-creatives` | X | n/a in v1 — no reliable promoted-content signal across timelines | — |
| `landing-page-audit` | Meta | `brilliant_gum/facebook-ads-library-scraper` (`resolveSnapshotUrls: true`) | — |
| `landing-page-audit` | Google | `apify/google-search-scraper` (`focusOnPaidAds: true`, `directUrl`) | `dz_omar/google-ads-scraper` (`destinationUrl`) |
| `landing-page-audit` | X | n/a in v1 — heuristics not reliable enough for landing-page extraction | — |
| `cross-platform-audit` | All five | Run Meta + Google + TikTok + LinkedIn primaries in parallel; X workaround runs separately with caveat. Merge by advertiser. | — |

**X (Twitter) heuristic filter** — after scraping, flag a tweet as *likely promoted* if any of the following hold:

- `card` field is non-empty (website cards / CTAs are commonly attached to promoted tweets)
- `source` field contains "Ads" (e.g. "Twitter Ads")

Surface results with the explicit caveat: *"X has no public ad library; results below are tweets from the brand's own timeline that match promoted-content heuristics. They will miss promoted-only ads that appear in other users' feeds."*

### Step 2: Fetch Actor Schema

Fetch the Actor's input schema and current pricing (free):

```bash
deepspace integrations invoke apify/get-actor --json -y -d '{"actorId":"ACTOR_ID"}' > actor.json
# data.inputSchema.properties: parameters with descriptions, enums and defaults
# data.inputSchema.required:   required parameters
# data.pricing:                pricing model, per-event prices, minimalMaxTotalChargeUsd
jq '.data.inputSchema.required, (.data.inputSchema.properties | keys)' actor.json
```

Replace `ACTOR_ID` with the selected Actor (e.g., `apify/facebook-ads-scraper`). For the README (capabilities, examples, gotchas), read the Actor's Apify Store page, `https://apify.com/ACTOR_ID`.

### Step 3: Ask User Preferences

Before running, ask:

1. **Output format**:
   - **Quick answer** (default) — synthesized answer in chat, no file saved
   - **CSV** — full export saved to disk
   - **JSON** — full export saved to disk
2. **Result count** — defaults by intent:

   | Intent | Default count |
   |--------|---------------|
   | `competitor-ads` | 30 |
   | `keyword-ads` | 30 |
   | `top-creatives` | 20 |
   | `landing-page-audit` | 50 |
   | `cross-platform-audit` | 15 per platform |

3. **Country** — default `US`. For TikTok library specifically, default `DE` (EU-only) and warn the user; for global TikTok use `source: creative_center`. X routes are global by handle/keyword, no country parameter.

**Cost safety**: Always set a sensible result limit in the Actor input (e.g., `maxResults`, `resultsLimit`, or the equivalent field per Actor schema). Warn the user before runs of 500+ ads — `apify/facebook-ads-scraper` charges per ad and X primaries charge per tweet.

### Step 4: Run the Actor and Fetch Results

Two steps: start the run, then poll it until it finishes. The finished run returns the dataset items directly.

**Start the run** — returns a `jobId` straight away:

```bash
deepspace integrations invoke apify/run-actor --json -y \
  -f - <<'JSON' > run.json
{"actorId":"ACTOR_ID","input":JSON_INPUT,"maxItems":30,"maxTotalChargeUsd":1,"timeout":600}
JSON
JOB=$(jq -r '.data.jobId' run.json)
```

**Poll and save results** — every ~6 s until `data.status` is terminal, for at most the run's timeout plus 2 minutes (then report the jobId instead of starting a new run); the items land in `data.items`:

```bash
for i in $(seq 120); do
  deepspace integrations invoke apify/get-run --json -y -d "{\"runId\":\"$JOB\"}" > result.json
  case "$(jq -r '.data.status' result.json)" in SUCCEEDED|FAILED|ABORTED|TIMED-OUT) break;; esac
  sleep 6
done
jq '.data | {status, costUsd, count: (.items | length)}' result.json
```

If `items` came back as a full page, fetch the rest with `{"runId":"<jobId>","offset":<items so far>}` until a page is empty. Then pick the variant based on the user's preference:

```bash
# Quick answer: field names + top 5 in chat (no file)
jq '.data.items[0] | keys' result.json
jq '.data.items[:5]' result.json

# JSON file
jq '.data.items' result.json > YYYY-MM-DD_filename.json

# CSV file (flat fields; pick the columns you need)
jq -r '.data.items | (.[0] | keys_unsorted) as $k | ($k | @csv), (.[] | [.[$k[]] | tostring] | @csv)' result.json > YYYY-MM-DD_filename.csv
```

**Tip:** run further analysis from the saved file rather than re-polling the run.

**Cross-platform audit (parallel runs):** For `cross-platform-audit`, start Meta + Google + TikTok + LinkedIn primaries one after another (each `run-actor` call returns immediately), then poll each `jobId`. Example:

```bash
deepspace integrations invoke apify/run-actor --json -y -f - <<'JSON' > meta_run.json
{"actorId":"apify/facebook-ads-scraper","input":<META_INPUT>,"maxTotalChargeUsd":1}
JSON
deepspace integrations invoke apify/run-actor --json -y -f - <<'JSON' > google_run.json
{"actorId":"dz_omar/google-ads-scraper","input":<GOOGLE_INPUT>,"maxTotalChargeUsd":1}
JSON
deepspace integrations invoke apify/run-actor --json -y -f - <<'JSON' > tiktok_run.json
{"actorId":"data_xplorer/tiktok-ads-library-fast","input":<TIKTOK_INPUT>,"maxTotalChargeUsd":1}
JSON
deepspace integrations invoke apify/run-actor --json -y -f - <<'JSON' > linkedin_run.json
{"actorId":"silva95gustavo/linkedin-ad-library-scraper","input":<LINKEDIN_INPUT>,"maxTotalChargeUsd":1}
JSON
# Then poll each .data.jobId with apify/get-run as above; X workaround runs separately with caveat.
```

**Combining with `jq` for quick extraction:**

```bash
# Discover real field names from one sample item (Actor outputs vary —
# use this before composing further jq queries)
jq '.data.items[0]' result.json

# X heuristic filter on a saved tweets file: keep items with non-empty card
# or source containing "Ads"
jq '[.[] | select((.card != null and .card != "") or (.source != null and (.source | contains("Ads"))))]' \
  YYYY-MM-DD_x_tweets.json
```

### Step 5: Analyze Results and Deliver Answer

Synthesize, don't dump. Patterns by intent:

| Intent | What the synthesis surfaces |
|--------|------------------------------|
| `competitor-ads` | Total ads found, active vs inactive split, top creative formats, top 5 ad copy snippets, list of unique landing-page domains. For X specifically: total tweets scraped, count flagged as likely-promoted, top 5 flagged tweets with the heuristic-detection caveat. |
| `keyword-ads` | Top 5 advertisers running ads on this keyword, total ads, country split |
| `top-creatives` | Top 5 by `daysRunning` (Meta) or CTR (TikTok), with creative summary, link to Ad Library entry |
| `landing-page-audit` | List of unique landing URLs, grouped by domain, with ad counts pointing at each |
| `cross-platform-audit` | Per-platform ad count and tone summary, then a "where they're spending most" inference |

**Suggested follow-ups** — keyed off the intent that just ran:

| If user just ran… | Suggest next |
|-------------------|--------------|
| `competitor-ads` (Meta) | Stack with `apify-competitor-intelligence` to add their FB Page posts, IG profile, and Google Maps reviews |
| `landing-page-audit` (any) | Stack with `apify-ecommerce` (`tech-stack` intent) to detect the platform behind the landing pages, or with `apify-lead-generation` to enrich destination domains with contact info |
| `top-creatives` (TikTok / Meta) | Stack with `apify-influencer-discovery` if any creatives are influencer collabs |
| `keyword-ads` (Google / Meta) | Stack with `apify-trend-analysis` to see whether the keyword is rising or falling on Google Trends / Instagram / TikTok |
| `cross-platform-audit` | Stack with `apify-content-analytics` for the brand's organic content side; combined paid + organic picture |

## Quirks

- **TikTok keyword search is loose.** Searching "Nike" can return ads from unrelated advertisers (Interactive Brokers, Shopify in our test; searching "notion" returned small creators). Always post-filter by `Advertiser Name` matching the user's intended brand; warn the user if zero matches after filter.
- **TikTok Ads Library is EU/EEA/UK only.** `data_xplorer/tiktok-ads-library-fast` takes `region` (an EU country code such as `DE` / `FR` / `IT` / `NL`, or `all` for every library region) plus `query` and `queryType` (`"1"` keyword, `"2"` exact advertiser name), `maxAds`, `adStatus` (`"1"` active, `"0"` all). Output fields have spaces: `Advertiser Name`, `Ad Dates`, `Ad Reach`, `Ad Targeting`, `Ad Detail URL`. For US/global coverage, use the Creative Center (`burbn/tiktok-top-ads-spy` or `fetch_cat/tiktok-ads-library-scraper` with `regions: ["US"]`) — different fields (CTR, likes, no targeting data).
- **`dz_omar/google-ads-scraper` requires `resultsPerQuery >= 10`.** Smaller values fail validation. Always set 10+ even for small intents.
- **`apify/facebook-ads-scraper` takes URLs, not keywords.** For `competitor-ads`: build `https://www.facebook.com/<PageName>` from the brand name. For `keyword-ads`: build a Meta Ad Library URL with `q=<keyword>&country=<XX>`.
- **`apify/google-search-scraper` paid-ads mode** has a built-in retry (up to 3) when no paid results are found — sometimes a query genuinely has no paid results. Treat empty `paidResults` as a valid answer, not an error.
- **LinkedIn Ad Library URL construction:** company URL `https://www.linkedin.com/company/<slug>/` is allowed but slow and ignores filters. For `competitor-ads` use `https://www.linkedin.com/ad-library/search?accountOwner=<slug>&countries=<XX>`. For `keyword-ads` use `?keyword=<term>&countries=<XX>`.
- **X has no public ad library.** Coverage is heuristic only. The route uses `apidojo/twitter-scraper-lite` to scrape a brand's own tweets (or keyword search results), then flags items with non-empty `card` field or `source` containing "Ads" as *likely* promoted. This will miss promoted-only tweets that never appear in the brand's own timeline.
- **X session sensitivity.** If the primary X Actor returns only `noResults` sentinels, switch to the fallback before declaring zero results.
- **Pricing.** Check each Actor with `apify/get-actor` before quoting. At the time of writing `apify/facebook-ads-scraper` charges about $0.0058 per ad; `data_xplorer/tiktok-ads-library-fast` $0.05 per run plus $0.002 per ad; `fetch_cat/tiktok-ads-library-scraper` $0.005 per run plus under $0.001 per ad; X primaries charge per tweet. Default counts (30 / 20 / 50) keep cost low. Warn before runs of 500+ ads.

## Error Handling

- Auth error → run `deepspace auth login`
- `Actor not found` → check Actor ID against the routing table
- Run status `FAILED` → read `data.statusMessage` from `apify/get-run`; retry once with corrected input
- Timeout / very long run → raise `timeout` (seconds, max 3600) in the `apify/run-actor` body, or reduce result count
- `SUCCEEDED` with 0 items → read `data.statusMessage`; several Actors report "no data" this way instead of failing
- 0 results → switch to the Fallback Actor; if still 0, try a different country code
- TikTok library: no EU country supplied → default to `DE` and warn the user
- `dz_omar/google-ads-scraper`: validation error on `resultsPerQuery` → bump to 10+
- X scraper: only `noResults` sentinels → switch to the fallback X Actor
- `proxy is required` error → add `"proxy": {"useApifyProxy": true}` to the input
