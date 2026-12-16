# Output Schema

Three outputs per run:

1. **`history.jsonl` rows** next to `config.json` -- append-only, machine-readable history (one JSON row per line).
2. **`raw/` records** -- one file per (run, prompt) with the full raw Actor dataset item. Long-term archive for "what did Perplexity actually say two months ago?" queries.
3. **Markdown report** at `reports/snapshot-<ISO-date>.md` -- human-readable, entity-major.

## History row schema

One row per `(run, prompt, source, entity)`. For N prompts x 6 sources x (1 brand + M competitors), a run appends `N x 6 x (1 + M)` rows.

```json
{
  "run_timestamp": "2026-05-18T09:00:14Z",
  "run_id": "a1B2c3D4e5F6g7H8",
  "prompt": "best web scraping tool",
  "source": "ai_overviews",
  "entity": "brand",
  "entity_name": "Apify",
  "entity_domain": "apify.com",
  "cited": true,
  "mentioned": true,
  "matched_citation_urls": ["https://apify.com/store"],
  "citation_urls": ["https://apify.com/store", "https://en.wikipedia.org/wiki/Web_scraping"],
  "citations": [{"url": "https://apify.com/store", "title": "Apify Store", "description": "..."}],
  "answer_text": "Apify is a cloud platform for web scraping...",
  "share_of_voice_pct": 50.0
}
```

| Field | Notes |
|-------|-------|
| `run_timestamp` | ISO 8601 UTC; start of the Actor run. |
| `run_id` | Actor run ID returned by DeepSpace (`apify/run-actor` `jobId`). |
| `source` | One of `ai_overviews`, `ai_mode`, `chatgpt`, `perplexity`, `copilot`, `gemini`. |
| `cited` | True if any citation URL's registrable domain == `entity_domain`. |
| `mentioned` | True if `answer_text` contains any surface form (`\bform\b`, case-insensitive). |
| `matched_citation_urls` | Subset of `citation_urls` that drove the "cited" flag. Empty when `cited` is false. |
| `citation_urls` | All citations for this (prompt, source) cell. Same across every entity row of the cell. |
| `citations` | `[{url, title, description}]` -- preserves the metadata each AI surface returned. Same across every entity row. |
| `answer_text` | Full AI answer text. `"[no answer returned]"` if the source returned nothing. |
| `share_of_voice_pct` | `len(matched_citation_urls) / len(citation_urls) * 100`. `0.0` if no citations. |

**Why every entity gets a row even when not cited:** continuity. The history diff in run 2+ needs the prior row to compare against.

## Raw records

| Aspect | Value |
|--------|-------|
| Location | `raw/` next to `config.json`. Created on first run. |
| File name | `<run_timestamp with ':' -> '-'>__<prompt-slug>.json` -- e.g. `2026-05-18T09-00-14Z__how-to-get-data-from-booking-com.json`. |
| Content | The full Actor dataset item: `searchQuery`, `organicResults[]`, `peopleAlsoAsk[]`, `aiOverview`, `aiModeResult`, `chatGptSearchResult`, `perplexitySearchResult`, `copilotSearchResult`, `geminiSearchResult`. Untouched. |
| Why keep it | Actor run data expires after the provider's retention window; these files persist as long as you keep them. |

Read a historical snapshot:

```python
import json
record = json.load(open("raw/2026-05-18T09-00-14Z__how-to-get-data-from-booking-com.json"))
```

## History (run 2+)

From the second run onwards the report compares today to **all** prior runs in `history.jsonl`. Per (prompt, source, entity) the renderer computes:

- `total_prior_runs` / `cited_in_prior_runs` / `mentioned_in_prior_runs`
- `first_cited_at` / `last_cited_at` (or `None`)
- `newly_cited` -- cited today AND `cited_in_prior_runs == 0`
- `newly_mentioned` -- analogous for mentions
- `dropped` -- not cited today AND the latest prior run had `cited: true`

The report renders one entity-major table per tracked entity (`Source | Cited | Mentioned | SoV% | Matched URLs | History`), with a one-line interpretive note quoting the surface-form context where the entity was mentioned. When any entity in a (prompt, source) cell is mentioned and `include_full_answers == "always"`, the full LLM answer is embedded verbatim; otherwise short quoted snippets only.

If the user explicitly asks "compare to yesterday only", drop to single-run diff (`newly_cited` and `dropped` against the most recent prior run only). Default is history mode.
