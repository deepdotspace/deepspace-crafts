---
name: competitor-engagers
description: Find people actively engaging with competitor LinkedIn posts. Given a website URL, the agent names the competitors and their LinkedIn pages for the user to approve; the script then fetches those companies' (and any listed employees') recent posts through Apify, collects the commenters and reactors, and outputs a deduplicated CSV of engaged prospects. Use when someone wants to find leads from competitor engagement, build outreach lists from LinkedIn activity, or analyze who interacts with competitor content.
user_invocable: true
---

# Competitor Engagers

Finds people who are actively engaging with your competitors on LinkedIn — the highest-intent prospects for cold outreach.

## Required step: Qualify with /icp-prompt-builder (do not skip)

After collecting the engager CSV, sample ~50 rows and run `/icp-prompt-builder` before scaling further. LinkedIn engagement alone doesn't guarantee ICP fit — someone who reacted to a competitor's post might be a peer, a candidate, a student, or an actual buyer. Qualifying filters separates them.

**Why required:** unfiltered engager lists typically have 30-50% non-ICP rows (fans, peers, recruiters, students). Running `/icp-prompt-builder` on a 50-row sample, tuning the qualification prompt, then applying it to the full list cuts wasted enrichment + send costs. Takes 10-15 min.

## Before you start

The LinkedIn scraping runs through DeepSpace (the Apify Actor `harvestapi/linkedin-company-posts`), so no RapidAPI, OpenRouter or Apify key is needed. Check the CLI is signed in:

```bash
deepspace auth whoami
```

If that fails, tell the user to run:

```bash
npm install -g deepspace
deepspace auth login
```

Usage is billed to their DeepSpace credits. Apify's price is about $0.002 per post, reaction or comment collected, so 20 competitors x 30 posts x 100 engagements is roughly $120, and the defaults below for 5 competitors are about $5 at most; DeepSpace's markup comes on top. The script stops at `--max-usd`.

## Steps

1. Parse the user's input. They must provide a website URL (e.g., "clay.com"). Ask for:
   - How many competitors to include (default: 5)
   - Posts per company (default: 30)
   - Any specific competitor LinkedIn URLs or competitor employee profile URLs to include

   If the user just says "run it" or provides only a URL, use all defaults.

2. Find the competitors yourself: read the user's site, name the closest competitors, and find each one's LinkedIn company page URL (`https://www.linkedin.com/company/<slug>/`). `deepspace integrations invoke exa/findSimilar --json -y -d '{"url":"https://clay.com","numResults":10}'` helps surface lookalikes. Show the list and let the user trim it before spending (this replaces the old `--dry-run`).

3. Run the script (one Apify run covers every competitor):
   ```bash
   python scripts/competitor_engagers.py --url={domain} \
     --competitor=https://www.linkedin.com/company/<competitor-1>/ \
     --competitor=https://www.linkedin.com/company/<competitor-2>/ \
     --posts={postsPerCompany} --reactions=50 --comments=50 --max-usd=5
   ```
   Add competitor employees by passing their profile URLs as more `--competitor` values. A small run takes a few minutes; large runs can take up to 30 minutes.

4. Once complete, read `~/output/competitor-engagers/{domain}-engagers.csv` and present:
   - Total unique engagers found
   - Top 10 most active engagers (by total_engagements)
   - Breakdown by competitor
   - Output file path

5. Offer follow-up actions:
   - "Want to filter to only people with 2+ engagements?"
   - "Want to enrich these with email addresses?" Commenters usually have a normal profile URL, which `prospeo/enrich-person` accepts (`{"only_verified_email":true,"data":{"linkedin_url":"..."}}`). Reactors often come back with coded URLs (`/in/ACoAA...`) that Prospeo rejects; for those, use the name plus the company from their headline with `anymailfinder/find-person` or `prospeo/enrich-person` (`first_name`, `last_name`, `company_name`).
   - "Want to run this for a different company?"

## CLI Reference

```
--url=<domain>            Your company's domain (required)
--competitor=<url>        LinkedIn company or profile URL (repeatable, required)
--posts=<n>               Posts per company (default: 30)
--reactions=<n>           Reactions collected per post (default: 50)
--comments=<n>            Comments collected per post (default: 50)
--since=<YYYY-MM-DD>      Oldest post date (default: 90 days ago)
--max-usd=<n>             Spending cap for the run (default: 5)
--out=<dir>               Output folder (default: ~/output/competitor-engagers)
```

## Notes

- Skips people whose headline says they work at the target company or a competitor ("at Pipedrive", "@HubSpot"), and company pages that engaged
- Comments and reactions only (reposts not collected)
- 90-day lookback window for posts
- Competitor employees' own posts are included only when you pass their profile URLs
- One row per person in output (deduplicated, sorted by engagement count); the raw Actor output is saved next to it as `{domain}-raw.json`

---

## What to do next

**Run `/icp-prompt-builder`** on a 50-row sample of the engagers CSV (required step — LinkedIn engagement alone doesn't guarantee ICP fit). Then `/list-quality-scorecard` on the filtered list.

**Or wait:** if your sample shows heavy non-ICP noise (>50% fans/peers/recruiters), the competitors you chose may be too broad. Re-run this skill with tighter competitor selection.

## Related skills

- `/icp-prompt-builder` — required filter pass on this skill's output
- `/list-quality-scorecard` — grade the filtered list
- `/list-builder` (Phase 5, emails) — if LinkedIn engagement doesn't include emails
- `/campaign-copywriting` — write copy referencing their specific engagement pattern
