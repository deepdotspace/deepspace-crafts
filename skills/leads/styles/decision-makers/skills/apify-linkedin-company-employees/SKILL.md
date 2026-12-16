---
name: apify-linkedin-company-employees
description: "Find the people behind a company on LinkedIn with no LinkedIn login, using two Apify Actors run through DeepSpace. Resolve website domains to verified LinkedIn company pages (george.the.developer/linkedin-company-by-domain), then list a company's employees filtered by job title, seniority, function and location, or only its owners, CXOs, VPs and directors (harvestapi/linkedin-company-employees). The domain resolver can also diff headcount and names between scheduled runs. Use when the user says find decision makers at a company, who works at a company in sales, list employees of a company on LinkedIn, get the LinkedIn page for these domains, build an ABM or outbound list from a domain list, watch headcount changes across a domain list, or asks for a LinkedIn company employees scraper. No emails or phone numbers. The domain resolver is built by this skill's author (see Disclosure)."
author: George Kioko
author_url: https://github.com/the-ai-entrepreneur-ai-hub
license: Apache-2.0
metadata:
  category: data-extraction
  keywords: "linkedin, company-employees, decision-makers, c-level, founders, vp, director, domain-to-linkedin, company-url, abm, outbound, lead-list, sales-intelligence, recruiting, headcount-monitoring, b2b"
---

# LinkedIn Company Employees and Decision Makers

Turn a company name, a LinkedIn company URL or a plain website domain into rows of real people from LinkedIn's own people search, filtered by job title, seniority, function and location, with no LinkedIn account, cookies or login. Two Actors cover the chain. Pick one, or run them back to back.

**Disclosure:** the domain resolver (`george.the.developer/linkedin-company-by-domain`) is built and published by the author of this skill. The author's two people Actors (`george.the.developer/linkedin-company-employees-scraper`, `george.the.developer/linkedin-decision-makers-finder`) are not routed in this DeepSpace version: in our December 2026 test runs through DeepSpace their Google search requests failed and they returned no company-matched rows, so the people step uses `harvestapi/linkedin-company-employees` (unaffiliated) instead. No affiliate or referral parameters are used on any link in this skill.

## Example prompts

Prompts this skill handles:

- "Find the decision makers at Stripe and Shopify, sales and marketing only."
- "List the engineering managers at Microsoft in Seattle on LinkedIn."
- "Here are 300 customer domains. Give me their LinkedIn company pages, then the VPs at each."

Out of scope (the boundary):

- Emails or phone numbers. The rows carry name, current position, location and profile URL. Feed the `linkedinUrl` values to an email finder (DeepSpace has `anymailfinder/find-person` and `prospeo/enrich-person`).
- Tracking who joined or left a company between runs. Use the people Actor's `recentlyChangedJobs` filter for recent movers; there is no per-company diff.

## Before you start

This skill runs its Apify Actors through DeepSpace, so you need no Apify account, token or MCP server. Check that the DeepSpace CLI is installed and logged in:

    deepspace auth whoami

If that fails, ask the user to run:

    npm install -g deepspace
    deepspace auth login

Actor usage is billed to their DeepSpace account at Apify's cost. Each command below starts a run and returns a `jobId`; poll it until it finishes (see "Running an Actor").

### Running an Actor

    deepspace integrations invoke apify/run-actor --json -y -f - <<'JSON'
    {"actorId":"<user>/<actor>","input":{...},"maxTotalChargeUsd":1,"timeout":1200}
    JSON
    # -> {"ok":true,"data":{"jobId":"..."}}
    deepspace integrations invoke apify/get-run --json -y -d '{"runId":"<jobId>","offset":0}'
    # poll every ~6 s until data.status is SUCCEEDED (or FAILED / ABORTED / TIMED-OUT); stop after the run's timeout plus 2 minutes and report the jobId instead of starting a new run.
    # data.items holds the dataset items, data.costUsd the run's cost. If you got a full page,
    # call again with offset = items so far until a page comes back empty.

- `maxTotalChargeUsd` caps what the run may spend (max 25). It is the run charge limit this skill talks about below.
- `apify/get-actor` `{"actorId":"..."}` (free) returns the Actor's input schema and current pricing.

## Actor routing

| User need | Actor ID | Tier | Billed event |
|-----------|----------|------|--------------|
| Employees at named companies, any seniority, filtered by job title, seniority, function or location; leaders only via `seniorityLevelIds` | `harvestapi/linkedin-company-employees` | community | $0.003 per short profile, $0.008 per full profile, $0.02 per run (minimum run charge limit $0.05) |
| Website domains to verified LinkedIn company pages, with headcount and follower counts | `george.the.developer/linkedin-company-by-domain` | community | $0.0075 per resolved domain, $0.002 per run |

How to choose:

1. The user has domains, not company names. Start with the domain resolver. Its `linkedinUrl` output is the exact `companies` input the people Actor wants.
2. The user wants leaders only. Run the people Actor with `seniorityLevelIds` set to director and above (`220`, `300`, `310`, `320`), and `functionIds` for the departments they named.
3. The user wants a wider list, a specific title set or managers. Run the people Actor with `jobTitles`, `locations` and the seniority levels they want.
4. The user wants change tracking. Only the domain resolver supports it today. `mode: "monitor"` adds one free `diff-summary` row per run with new and removed companies, headcount changes and name changes.

Prices are the Store list prices at the time of writing. Confirm live prices before a large batch with `apify/get-actor` (below).

## Run it through DeepSpace

Decision makers in sales and marketing at two companies, 20 rows in total (seniority: director, VP, CXO, owner; functions: `15` Marketing, `25` Sales):

```bash
deepspace integrations invoke apify/run-actor --json -y -f - <<'JSON'
{"actorId":"harvestapi/linkedin-company-employees","input":{"companies":["https://www.linkedin.com/company/stripe/","https://www.linkedin.com/company/shopify/"],"maxItems":20,"seniorityLevelIds":["220","300","310","320"],"functionIds":["15","25"],"profileScraperMode":"Short ($4 per 1k)"},"maxItems":20,"maxTotalChargeUsd":0.5,"timeout":1200}
JSON
```

Engineering managers at one company in Seattle, capped at 25 rows:

```bash
deepspace integrations invoke apify/run-actor --json -y -f - <<'JSON'
{"actorId":"harvestapi/linkedin-company-employees","input":{"companies":["https://www.linkedin.com/company/microsoft/"],"jobTitles":["Engineering Manager","Director of Engineering"],"locations":["Seattle"],"maxItems":25,"profileScraperMode":"Short ($4 per 1k)"},"maxItems":25,"maxTotalChargeUsd":0.5,"timeout":1200}
JSON
```

Domains to LinkedIn company pages, unresolved rows included so coverage is visible:

```bash
deepspace integrations invoke apify/run-actor --json -y -f - <<'JSON'
{"actorId":"george.the.developer/linkedin-company-by-domain","input":{"domains":["stripe.com","vercel.com","gitlab.com"],"includeUnresolved":true},"maxTotalChargeUsd":0.5,"timeout":1200}
JSON
```

Each call returns a `jobId`. Poll `apify/get-run` with it (see "Running an Actor") to get the rows in `data.items` and the cost in `data.costUsd`.

Fetch the live input schema and prices of the Actor you picked before building an input that is not shown here, and check required fields, types and limits against it (the full seniority, function and industry ID lists are in the schema's field descriptions):

```bash
deepspace integrations invoke apify/get-actor --json -y -d '{"actorId":"harvestapi/linkedin-company-employees"}'
```

## Workflow: domains to decision makers (the outbound list)

1. Run the domain resolver with the user's domains. Up to 50,000 per run, duplicates collapse automatically, `maxDomains` defaults to 1000.
2. Keep rows where `confidence` is `high` or `medium` and `linkedinUrl` is not null. Rows with `confidence: "low"` are free and mean no verified match. Report the unresolved count to the user instead of guessing.
3. Pass the kept `linkedinUrl` values as `companies` to the people Actor with the leader `seniorityLevelIds`, the user's departments as `functionIds`, and `maxItems` as the run cap. For an even spread across many companies the schema also offers `companyBatchMode: "one_by_one"` with `maxItemsPerCompany`; check a small run first, since our one test of it returned no rows.
4. Dedupe on `linkedinUrl`. Group by company (`currentPositions[0].companyName`), then title.
5. Report counts: domains in, resolved, decision makers delivered, and the runs' `costUsd`.

## Workflow: employees by title and location

1. Pass LinkedIn company URLs, not names; the people Actor needs the URL.
2. Put the titles the user cares about in `jobTitles`, places in `locations`. LinkedIn matches these loosely ("UK" may not resolve; write "United Kingdom").
3. Cap spend with `maxItems` and the run's `maxTotalChargeUsd`. A broad title word plus a seniority filter (`"jobTitles":["Marketing"]` with director and above) finds more than an exact title like "Head of Growth".
4. Check `currentPositions[0].title` on each row before presenting a person as holding a title; LinkedIn's title filter also matches past or loosely related titles.

## Workflow: watch a domain list for changes

1. Run the domain resolver with `mode: "monitor"` and a stable `monitorBatchId` on whatever schedule the user already has (cron, a scheduled agent task). DeepSpace runs Actors on demand only; it has no saved Apify tasks or schedules. Snapshots live in a named key-value store on the Apify account that runs the Actor (`company-by-domain-snapshots`) and are never charged. Through DeepSpace that account is shared, so make `monitorBatchId` unique to the user (for example `acme-customers-7f3k2`), never the `default` value or a generic name.
2. Add `forceRefresh: true`, or set `cacheTtlDays` below the schedule interval. Without that, a domain resolved in the last 30 days comes back from the cache with its old name and headcount, so no change can show. Refreshed rows are billed again.
3. Each run adds one free row with `recordType: "diff-summary"`, `isFirstRun`, `previousRunAt`, `newCompanies[]`, `removedCompanies[]`, `headcountChanges[]` and `nameChanges[]`. The first run only saves the baseline. Filter on `recordType` before mixing it with the company rows (`recordType: "company"`).
4. `removedCompanies` stays empty when the run was cut short by the charge limit, the time budget or `maxDomains`. The row then carries `removalsUnavailable`.

## What you get

People Actor (short mode), one row per profile:

- `firstName`, `lastName`, `linkedinUrl`, `location.linkedinText`, `openProfile`, `premium`, `pictureUrl`
- `currentPositions[]` with `companyName`, `title`, `current`, `tenureAtPosition`, `tenureAtCompany`
- Full mode (`"Full ($8 per 1k)"`) adds headline, about, experience, education and skills.

Domain resolver, one row per domain:

- `domain`, `linkedinUrl`, `companyName`, `confidence` (`high`, `medium`, `low`), `method` (for example `homepage-sameas`)
- `employeeCount`, `followers`, `websiteStatus`, `cached`, `charged`, `recordType` (`company`)
- In `mode: "monitor"`, one extra free row with `recordType: "diff-summary"` (see the workflow above)

## Inputs

People Actor (`harvestapi/linkedin-company-employees`):

- `companies` (array): LinkedIn company URLs.
- `jobTitles`, `pastJobTitles`, `locations`, `schools`, `searchQuery`, and the matching `exclude*` lists.
- `seniorityLevelIds`: `100` In Training, `110` Entry Level, `120` Senior, `130` Strategic, `200` Entry Level Manager, `210` Experienced Manager, `220` Director, `300` Vice President, `310` CXO, `320` Owner / Partner.
- `functionIds` (LinkedIn functions), for example `4` Business Development, `8` Engineering, `10` Finance, `12` Human Resources, `15` Marketing, `18` Operations, `19` Product Management, `25` Sales, `26` Customer Success and Support.
- `industryIds`, `companyHeadcount`, `yearsAtCurrentCompanyIds`, `yearsOfExperienceIds`, `recentlyChangedJobs`.
- `profileScraperMode`: `"Short ($4 per 1k)"`, `"Full ($8 per 1k)"` (default) or `"Full + email search ($12 per 1k)"`. Short is enough for a lead list.
- `maxItems`, `maxItemsPerCompany`, `companyBatchMode` (`all_at_once` or `one_by_one`): the spend caps.

Domain resolver:

- `domains` (array, required), with or without protocol, up to 50,000 per run.
- `mode` (`resolve` or `monitor`), `monitorBatchId` (string, default `default`; make it unique, see the monitor workflow)
- `includeUnresolved` (boolean, default true), `forceRefresh` (boolean, default false), `cacheTtlDays` (default 30)
- `maxDomains` (integer, default 1000), `concurrency` (default 10, above 25 some sites rate limit), `useVpsRender` (default true)

## Cost

Both Actors are pay per event. Unresolved and cached domain lookups and the domain resolver's monitor row are free.

Worked shapes at list price:

- 10 companies, 10 decision makers each, short mode: $0.02 plus 100 x $0.003, about $0.32.
- 1 company, 25 employees, full mode: $0.02 plus 25 x $0.008, $0.22.
- 1,000 domains, 850 resolved: $0.002 plus 850 x $0.0075, about $6.38.

`maxTotalChargeUsd` on the run stops it cleanly, status `SUCCEEDED`, when reached (the people Actor needs at least $0.05). A run that returns fewer rows than expected with status `SUCCEEDED` hit that limit, the time budget, or the end of LinkedIn's results; the run's `statusMessage` from `apify/get-run` usually says which. Raise `maxTotalChargeUsd` only when the charge limit was the cause.

Suggested confirmation thresholds: mention the estimate under about $5, warn the user over about $5, get explicit confirmation over about $20. Present cost as "around $X", never as a guarantee. See `references/gotchas.md`.

## Honest limits

- No emails or phone numbers in short mode. The email search mode exists but costs 3x; a dedicated email finder is usually better.
- LinkedIn's people search filters by the company page people list as their employer, which includes freelancers and people who mis-tag their employer. Read `currentPositions[0].title` before trusting a row (a test run for Notion leaders returned the real CRO alongside two freelancers who list Notion).
- The domain resolver's monitor mode compares cached values unless `forceRefresh` is on (30 day cache).
- The domain resolver returns the LinkedIn page, headcount and followers. It does not return employees; chain into the people Actor for that.
- Large lists finish with partial coverage rather than failing; split them.

## Troubleshooting

- Zero rows for a company: check the `https://www.linkedin.com/company/<slug>/` URL (resolve it with the domain resolver if unsure), then loosen `jobTitles` or seniority filters.
- Run ended with fewer rows than the caps allow and status `SUCCEEDED`: read the run's `statusMessage`. A charge limit means raise `maxTotalChargeUsd` or split the company list.
- `linkedinUrl` null with `confidence: "low"` on a domain: no verified match. Try `forceRefresh: true` if the site changed recently; keep `useVpsRender` on for JavaScript-only homepages.
- Duplicates across runs: dedupe on `linkedinUrl`, never on name alone.

See `references/gotchas.md` for cost guardrails and error recovery, and `references/actor-index.md` for the routing table with prices and caps.
