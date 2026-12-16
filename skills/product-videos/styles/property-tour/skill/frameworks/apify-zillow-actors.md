<apify_zillow_actors>

## Purpose

The Apify actor stack for pulling Zillow listings + photos, and how to call it through DeepSpace (`deepspace integrations invoke apify/...`; no Apify token needed). Researched and validated 2026-06-27. Zillow hard-blocks naive `fetch`/headless scraping, so an actor is the reliable source of both the listing metadata and the photos — Claude cannot "just grab" the images from a URL.

## The Stack

| Role | Actor (`username/name`) | Use it for |
|------|-------------------------|------------|
| **Primary — detail + photos** | `maxcopell/zillow-detail-scraper` | One property → photos + address + price + beds/baths/sqft + year + room types + agent, in ONE call. This is the default for both input paths. |
| **Discovery — search** | `maxcopell/zillow-scraper` | "Find listings" from a Zillow search URL. Returns listing URLs + a dataset. |
| **Discovery — by ZIP** | `maxcopell/zillow-zip-search` | "Find listings in 07042" — search by ZIP code with filters. |
| **Fallback — images only** | `burbn/zillow-property-images-scraper` | If the detail scraper's photo set is thin; hi-res images to 1536px from `propertyUrls`. |

**Why this stack:** the maxcopell suite is built to chain — a search actor writes a dataset, and the detail scraper reads it via its `searchResultsDatasetId` input. So discovery and single-property paths share one downstream actor (the detail scraper), which is the one that returns photos.

## How to Call (DeepSpace CLI)

Runs are billed to the user's DeepSpace account at Apify's cost. `maxTotalChargeUsd` caps a run.

1. **Inspect input** (only if unsure of fields): `deepspace integrations invoke apify/get-actor --json -y -d '{"actorId":"maxcopell/zillow-detail-scraper"}'` returns pricing and the input schema.
2. **Run** the actor. Write the body to a file (or a quoted heredoc, as here) so an address with an apostrophe can't break the shell quoting:
   ```bash
   cat > body.json <<'JSON'
   {"actorId":"maxcopell/zillow-detail-scraper","input":{...},"maxTotalChargeUsd":0.5,"maxItems":5}
   JSON
   deepspace integrations invoke apify/run-actor --json -y -f body.json
   # -> {"ok":true,"data":{"jobId":"<run id>","datasetId":"...","status":"READY"}}
   ```
   Resubmit only if the reply is a clear refusal (rate limit / 429). After a timeout or "fetch failed", don't run it again — the first run may be going and would be billed twice; poll or report the error instead.
3. **Poll** every ~8 s until `data.status` is `SUCCEEDED`, or stop on `FAILED`/`ABORTED`/`TIMED-OUT`. Give up after 10 minutes and report the run id. A finished run returns the dataset in `data.items` and the real charge in `data.costUsd`:
   ```bash
   deepspace integrations invoke apify/get-run --json -y -d '{"runId":"<jobId from step 2>"}'
   ```

### Detail scraper input — by URL (most common)

```json
{
  "startUrls": [
    { "url": "https://www.zillow.com/homedetails/17-Zelma-Dr-Greenville-SC-29617/11026031_zpid/" }
  ],
  "propertyStatus": "FOR_SALE"
}
```

### Detail scraper input — by address

```json
{
  "addresses": ["18 Zelma Dr, Greenville, SC 29617"],
  "propertyStatus": "FOR_SALE"
}
```

### Chaining discovery → detail

```json
// after running maxcopell/zillow-zip-search and getting its dataset id:
{ "searchResultsDatasetId": "<dataset-id-from-search-run>" }
```

## What the Detail Scraper Returns (validated)

Per its README, each result includes: price + listing status, full address + coordinates, home type, year built, lot size, living area, room counts and **room types**, parking/garage, HOA/fees, interior/exterior features, **image URLs and rich media links**, agent/broker contact + license, tour availability, MLS/attribution, parcel/tax ids, tax + price history, nearby/comparable listings, schools.

The fields this skill needs, as the detail scraper names them: `listingAddress.full`, `listingPrice.formatted`, `bedrooms`/`bathrooms`/`livingArea`, `yearBuilt`, `agent`/`broker`, and the **image list** `listingPhotos[].url` (up to 1536 px; feeds `source-images/` and the per-room animation). The ZIP search returns `propertyUrl` per listing, which goes into the detail scraper's `startUrls`.

## propertyStatus matters

Zillow serves for-sale, for-rent, and sold via different methods, so the detail scraper needs `propertyStatus` to match the listing. If it's wrong, the actor self-corrects but spends extra requests. Defaults: active listing → `FOR_SALE`; sold comps → `RECENTLY_SOLD`; rentals → `FOR_RENT`.

## Cost

All PAY_PER_EVENT, sub-cent per property on the free tier (detail scraper ~$0.0036/result, search ~$0.0023/result; cheaper at higher Apify tiers). Scraping cost is negligible next to the video clips (verified 2026-12: a 3-result ZIP search cost $0.006 and one detail scrape $0.003) — the room count (curation) is the real cost lever, not the scrape.

## Anti-Patterns

| Anti-Pattern | Why It's Bad | Fix |
|-------------|-------------|-----|
| Trying to fetch Zillow photos with curl/headless directly | Zillow blocks it; you get nothing or a CAPTCHA | Always route images through the actor |
| Running the images-only actor AND the detail scraper for one property | Detail scraper already returns photos — double spend | Use detail scraper alone; images actor only as a fallback |
| Omitting `propertyStatus` on a sold/rental listing | Extra requests, slower, possible wrong record | Pass the correct status |
| Re-scraping on every run | Wastes events; photos already in source-images/ | Reuse the saved source-images/ when regenerating clips |

## Source

Apify Store, Real Estate category. Actor IDs current as of 2026-06-27; re-verify with `search-actors "Zillow"` if a run 404s or an actor is deprecated.

</apify_zillow_actors>
