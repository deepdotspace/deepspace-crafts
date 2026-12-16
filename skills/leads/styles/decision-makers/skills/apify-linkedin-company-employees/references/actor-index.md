# Actor index, apify-linkedin-company-employees

Routing table for the two Actors this skill uses. The domain resolver is built and published by the author of the skill (see the Disclosure in SKILL.md); `harvestapi/linkedin-company-employees` is unaffiliated. Prices are Store list prices at the time of writing; confirm with `deepspace integrations invoke apify/get-actor --json -y -d '{"actorId":"<actor-id>"}'`.

| Platform | User intent | Actor ID | Tier | Notes |
|----------|-------------|----------|------|-------|
| LinkedIn | Employees at named companies filtered by job title, seniority, function, location; leaders only via `seniorityLevelIds` (`220` Director, `300` VP, `310` CXO, `320` Owner / Partner) | `harvestapi/linkedin-company-employees` | community | Pay per event. `short-profile` $0.003, `full-profile` $0.008, `full-profile-with-email` $0.012, `actor-start` $0.02. Minimum run charge limit $0.05. Caps: `maxItems`, `maxItemsPerCompany` (with `companyBatchMode: "one_by_one"`). 30-day success rate 98.3% (Dec 2026). |
| LinkedIn | Website domains to verified LinkedIn company pages with headcount and followers | `george.the.developer/linkedin-company-by-domain` | community | Pay per event. `company-resolved` $0.0075 per high or medium confidence row, `apify-actor-start` $0.002. Unresolved, low confidence and cached (30 days) rows free. Caps: 50,000 domains per run, `maxDomains` default 1000, timeout 2 h. `mode: "monitor"` adds one free `diff-summary` row per run (new and removed companies, headcount and name changes) per `monitorBatchId`. Pair it with `forceRefresh: true`, the 30 day cache hides changes otherwise. |

Not routed: `george.the.developer/linkedin-company-employees-scraper` and `george.the.developer/linkedin-decision-makers-finder` (the author's Google-index people Actors). Run through DeepSpace in December 2026, their Google search requests failed ("0 succeeded, 2 failed" and "1 succeeded, 2 failed") and they returned no company-matched rows.

## Chaining

Domain resolver `linkedinUrl` (keep `confidence` high or medium) feeds `companies` on the people Actor, which takes LinkedIn company URLs.

## How to extend

1. Fetch a live input schema: `deepspace integrations invoke apify/get-actor --json -y -d '{"actorId":"harvestapi/linkedin-company-employees"}'` (see `data.inputSchema`)
2. Add a row above with the user intent that should trigger it.
