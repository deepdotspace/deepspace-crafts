---
name: audience-research
description: Mine where your audience actually talks (reviews, Reddit, YouTube comments, communities) and produce two brand files, audience.md (segments, awareness, jobs-to-be-done, watering holes) and voc.md (verbatim pain/desire/objection language with sources). Use it before positioning or copy work, when launching into a new market, or when copy keeps missing because nobody knows how customers actually describe the problem.
when_to_use: research my audience, who is my audience, voice of customer, what do customers say, mine reviews, customer language, refresh my audience research, why isn't my copy landing, audience for X
argument-hint: "[product URL or description; optionally 'refresh' to diff against existing research]"
metadata:
  boring:
    version: 4.1.1
    layer: foundation
    reads: [positioning#market-assessment, brand-manifest]
    writes: [audience, voc]
    optional-keys: []
---

# Audience Research

Find the rooms where your buyers complain, compare, and confess, and bring back their
exact words. Done means two files: an audience profile where every claim traces to
evidence, and a verbatim language bank that lets every downstream skill enter the
conversation already happening in the customer's head. The judgment this skill carries:
knowing which sources are signal for which business, and refusing to launder paraphrase
as voice-of-customer. The method is a floor, not a ceiling. When the category in front
of you argues for different sources or sequence, take them and say why.

## Before you start

The live mining (Reddit threads with their comments, review pages, YouTube comments,
X replies, Google and Amazon reviews) runs through DeepSpace, so you need no Firecrawl,
Exa, Apify or other provider keys. Run `deepspace auth whoami`. If it fails, ask the user
to run:

```
npm install -g deepspace
deepspace auth login
```

Usage is billed to their DeepSpace account at the provider's cost. A full run is usually
well under $1 (one Reddit pull of 10 threads with 8 comments each costs about $0.06; a
review-page read about $0.004). If they'd rather not, the skill still works on your own
WebSearch and WebFetch, with smaller samples labelled as such.

## Context

Only if `./brand/`, `./brands/` or `MARKETING.md` exists (nothing to load otherwise), run:
`python3 ${CLAUDE_SKILL_DIR}/../start-here/scripts/brand_context.py --for audience-research`
(If the script or python3 is unavailable, read the files named in `reads:` directly,
section-anchored where specified. If none exist, proceed standalone. Ask only for what
the task strictly requires.)

If `positioning.md#market-assessment` exists, use its declared `Category:` and the known
competitors as mining seeds. If `audience.md` or `voc.md` already exist (check `brand.yaml`), default to
**Refresh mode** unless the user asks to start over.

## Modes

- **Full research** (default): Phases 1-4 below. Needs a product URL or a one-line
  description + category.
- **Refresh** ("refresh my audience research"): diff new mining against existing files.
  See Refresh mode.
- **Interview fallback**: no URL, web access failing, or the user explicitly wants a fast
  draft. See Interview fallback. The audience.md header carries `Data: MODEL KNOWLEDGE`, and
  the chat note says in plain words that this is a draft from category knowledge, not mined
  research. Never let it masquerade as mined research.
- **Quick Mode**: a narrow ask ("what do customers say about onboarding?", "mine pricing
  objections") gets a targeted mine of 2-3 sources on that theme only, appended to voc.md
  under the matching section. No source map ceremony, no full synthesis. Deliver, then
  one line of what's-next.

## Phase 1: Source map

From the product category, pick **5-8 mining sources**. This is a judgment call, not a
checklist: the wrong sources return polite noise; the right ones return rage, longing,
and exact vocabulary.

Highest-signal sources by business type:

| Business type | Mine first | Also strong | Usually weak |
|---|---|---|---|
| B2B SaaS | G2 + Capterra (2-4★), category subreddits, **competitor G2 reviews** | LinkedIn comment threads, niche Slack/Discord (if public), HN threads | Twitter praise, vendor case studies |
| E-com / consumer product | Amazon reviews (own + competitor, 2-4★), Reddit | Trustpilot, YouTube review comments, TikTok comments | Instagram comments (performative) |
| Mobile / app | App Store + Play Store reviews (sort: recent, not helpful), Reddit | YouTube tutorial comments | The app's own community (survivor bias) |
| Services / agency | Reddit ("anyone hired a...?" threads), X/LinkedIn discussions | Google/Clutch reviews, podcast episode comments | Testimonial pages |
| Local service business | Google reviews (2 to 4 stars) of the business and the top 3 in its map pack, Reddit trade and city threads ("anyone used a good plumber in...?"), Angi, Yelp and BBB complaints | Nextdoor and neighborhood groups when public, Thumbtack | The business's own testimonials page |
| Creator / info product | **YouTube comments on category videos** (not the creator's own), Reddit | X replies under big accounts in the niche, Udemy/Skool reviews of competing courses | The creator's own audience (already converted) |

Rules that govern the map:

- **Local example (sample business Hartline Plumbing, Dallas TX).** Mine its Google reviews and those of the top three plumbers in the map pack, one Dallas thread search ("plumber", "water heater", "overcharged"), and the one-to-three-star Angi or Yelp reviews. The switching triggers are usually showing up late, surprise bills and no callback. Those words become the language for ads and the first screen.
- **Competitor reviews outrank your own.** Your reviews tell you about your product;
  competitor reviews tell you about the market. Competitor 1-star reviews are switching
  triggers verbatim. Default: at least one miner on a competitor review surface.
- **Find the real subreddits, don't guess.** Search Reddit itself for the problem in
  the customer's words and verify the sub is alive (posts in the last week, comments per
  post >3) before assigning a miner to it. A dead sub burns a slot. With DeepSpace, run
  one Reddit search without comments (the Reddit row in DeepSpace calls below, with
  `"maxPostsPerSource":25,"includeComments":false`, about $0.03) and tally the
  `subreddit`, `createdAt` and `numComments` fields of what comes back. Use `exa/search`
  for forums, communities and review pages outside Reddit: it matches on meaning, so a
  thread that describes the problem in the customer's own words comes up even when no
  keyword matches. Exa returns no reddit.com pages, so don't use it for this step.
  Without DeepSpace, `site:reddit.com [category problem language]` in WebSearch does
  the job.
- **One source per distinct *conversation type*.** Reviews = post-purchase judgment.
  Reddit/forums = pre-purchase confusion and comparison. YouTube comments = aspiration
  and skepticism. Social = identity and hot takes. You want coverage across types, not
  five review sites.
- 5-8 sources is the budget. If the category is tiny (niche B2B), 4 deep sources beat 8
  thin ones. Say so and proceed.
- Hard caps: each miner ≤ 5 page fetches on its source and ≤ 8 minutes,
  no sub-agents. A miner that hits its cap returns its pack as-is, labelled
  `budget-capped`.

Keep the source map as working notes (source, type, why); it becomes Watering Holes in
audience.md, not chat output. Do not ask permission to mine unless access is ambiguous
(private community, login wall).

## Phase 2: Parallel mining

**Check the web first.** Before dispatching, make sure you can reach the web: the
DeepSpace calls work (the Phase 1 Reddit search counts), or your own WebSearch works. If
both are denied or error, the miners will be blocked too: don't dispatch them, go to
Interview fallback and say why in one line. If miners come back blocked anyway, do the
same with whatever they returned.

Review and forum pages are read with `firecrawl/scrape` through DeepSpace: full-page
reads, so every quote comes from the page itself and not a summary. Without DeepSpace,
WebFetch reads the public pages; where it returns only a summary, take the quote from
the search result with its full URL or report the skip.

Fan out **one subagent per source**, all in parallel, using the Task/Agent tool
(`general-purpose`). Each subagent's brief must include:

1. The source URL(s)/search strategy, the product, category, and known competitors.
2. Instruction to read `${CLAUDE_SKILL_DIR}/references/voc-mining-judgment.md` before
   mining. It carries the signal/noise rules (2-4★ first, specificity weighting,
   astroturf detection, "I wish it..." flags).
3. Budget: ≤ 5 page fetches, ≤ 8 minutes, no sub-agents. One DeepSpace call counts as one
   fetch. Return the pack when either is hit. Scraping order: the DeepSpace call for the
   source (paste its row from DeepSpace calls below into the brief, including the
   run-and-poll pattern for Apify), else WebFetch/WebSearch on public pages with the
   smaller sample labelled. Scrape real pages. Quotes from search-result snippets are
   acceptable only with the full source URL, never from memory.
4. The return contract: an **evidence pack** of 8-15 entries, no prose narrative:

```yaml
- quote: "<verbatim, unedited, keep typos, keep profanity, ellipses only for trims>"
  source_url: <full URL>
  source_type: review | reddit | youtube | forum | social
  date: <as precise as the page allows; "undated" if truly absent>
  context: <one line: who's speaking, star rating, what they were replying to>
  intensity: <1-5 per the rubric in voc-mining-judgment.md>
  theme: pain | desire | objection | vocabulary | switching-trigger
  segment_signal: <role/identity cues in the text, or "none">
```

Hard rules for miners: **verbatim or nothing**: paraphrase is not evidence; no quote
without a URL; skip inaccessible sources (login walls, blocked scrapes) and report the
skip rather than improvising; flag suspected astroturf entries instead of silently
including them.

### DeepSpace calls

Every call is `deepspace integrations invoke <provider>/<endpoint> --json -y -f body.json`,
with the body written to the file first (or passed as `-f -` with a quoted `<<'JSON'` heredoc).
Never put the body in single quotes: customer language is full of apostrophes ("can't keep
track") that break the command. Each call returns `{"ok":true,"data":{...}}`; `data.costUsd` is what it cost. Check a body with
`deepspace integrations info <provider>/<endpoint>` (or `apify/get-actor` for an actor)
rather than guessing field names. Keep runs small: about 10 posts or reviews per call.

| Source | Call | Body (the parts that matter) |
|---|---|---|
| Reddit threads + comments | `apify/run-actor` | `{"actorId":"automation-lab/reddit-scraper","input":{"searchQuery":"<problem words>","searchSubreddit":"<optional sub>","sort":"relevance","timeFilter":"year","maxPostsPerSource":10,"includeComments":true,"maxCommentsPerPost":8,"commentDepth":1,"commentSort":"top","includeNsfw":false},"maxItems":100,"maxTotalChargeUsd":0.3}`. Posts and comments come back as separate items (`type`); a comment's quote URL is its `permalink`. A known thread: `"urls":["<thread url>"]` instead of `searchQuery`. |
| Forums, communities, review pages outside Reddit | `exa/search` | `{"query":"<the problem as a customer would describe it>","numResults":10,"contents":{"highlights":{"numSentences":2}}}`; add `"includeDomains":[...]` to stay on one site |
| Read one review or forum page (G2, Capterra, Trustpilot, Clutch, Angi, Yelp, BBB, forum threads) | `firecrawl/scrape` | `{"url":"<page>","formats":["markdown"],"onlyMainContent":true}`. On G2 open the 2-4★ views directly: `https://www.g2.com/products/<product>/reviews?filters%5Bnps_score%5D%5B%5D=3`. Each G2 review has its own URL (`/survey_responses/<product>-review-<id>`) in the markdown; cite that. |
| YouTube comments | `youtube/search-videos`, then `apify/run-actor` | Find category and competitor videos: `{"q":"<category> for <audience>","maxResults":8}` (video id at `id.videoId`). Then `{"actorId":"streamers/youtube-comments-scraper","input":{"startUrls":[{"url":"https://www.youtube.com/watch?v=<id>"}],"maxComments":15,"sortCommentsBy":"TOP_COMMENTS"},"maxItems":15,"maxTotalChargeUsd":0.5}` (0.5 is the actor's minimum charge cap, not the cost) |
| X replies and hot takes | `twitterapi/search-tweets`, `twitterapi/tweet-replies` | `{"query":"<complaint words> lang:en min_faves:20","queryType":"Top"}` returns `tweets` with `id`, `url`, `text` and `likeCount`; then `{"tweetId":"<id>"}` for the replies under a viral complaint |
| Google reviews (local) | `serpapi/places-search`, then `serpapi/places-reviews` | `{"q":"<business or category> <city>"}` lists places in `local_results` with their `data_id`, rating and review count; then `{"data_id":"<id>"}` |
| Amazon reviews | `amazon/search-products` (to find the ASIN), then `apify/run-actor` | `{"actorId":"junglee/amazon-reviews-scraper","input":{"productUrls":[{"url":"https://www.amazon.com/dp/<ASIN>"}],"maxReviews":10,"filterByRatings":["threeStar"]},"maxItems":10,"maxTotalChargeUsd":0.5}`. Cite the plain `amazon.com/dp/<ASIN>` page, not the tagged search link. |

For App Store, Play Store, Trustpilot or Capterra reviews, try `firecrawl/scrape` on the
public page first; if it comes back empty, find an Apify actor with `apify/search-actors`
and check its input with `apify/get-actor`.

**Apify runs** start a job and return `data.jobId`. Poll every 6 seconds with
`apify/get-run` `{"runId":"<jobId>","offset":0}` until `data.status` is `SUCCEEDED`
(or `FAILED`, `ABORTED`, `TIMED-OUT`); the results are in `data.items`. Give up after
about 5 minutes and note the run id in voc.md instead of starting the run again. If a run holds
more items than one call returns, call again with `offset` set to the count you have.

**25 verbatim quotes across ≥3 source types is the bar for synthesis**. Reach it and
stop mining. Only if the first wave came back thin (under 15) run one second wave on the
two richest sources (competitor #2, "best alternative to X" threads). Still under 25?
Synthesize anyway. Record the confidence in the voc.md header (`Data: LIVE (n quotes, below
the 25 bar; segment claims are provisional)`) and say it once in plain words in the chat
note.

## Phase 3: Synthesis

This is where judgment earns its keep. Load `references/voc-mining-judgment.md` yourself
before synthesizing if you haven't already.

**Cluster pains by frequency × intensity.** A complaint mentioned 12 times at intensity 2
and one mentioned 4 times at intensity 5 with vivid language are different animals: the
first is a fact about the category, the second is often the campaign. Score both axes;
don't let raw counts alone pick the lead pain.

**Separate table stakes from differentiators.** Complaints every vendor in the category
receives (slow support, "pricing is confusing", onboarding friction) are table stakes.
Necessary to acknowledge, useless to lead with. Desires and pains that customers use to
*choose between* options are the differentiating material. Test: would this quote appear
under any competitor's reviews too? If yes, table stakes.

**Name the dominant emotion.** One word per segment: frustration, anxiety, embarrassment,
overwhelm, distrust, FOMO. Copy that matches the dominant emotion converts; copy that
matches the feature list doesn't. Cite the 2-3 quotes that earn the label.

**Harvest repeated exact phrases.** When three unrelated strangers use the same phrase
("I just want it to work", "death by a thousand integrations", "felt like I needed a
degree to set it up"), that phrase is headline material. Record it with its count in
voc.md's Vocabulary section, these go to /direct-response-copy untouched.

**Tag awareness level per segment** (Schwartz): unaware / problem-aware / solution-aware /
product-aware / most aware. Read it from the language: describing symptoms with no
category name = problem-aware; comparing named tools = product-aware; asking "is this
even possible?" = unaware-to-problem. Also note the category's sophistication stage if
the evidence supports it. What claims customers now roll their eyes at.

**Flag surprises.** Anything that contradicts the brand's current positioning
(`positioning.md#market-assessment`) or obvious founder assumptions gets its own section. The gold
is usually what the founder didn't expect: the segment nobody markets to, the "wrong" use
case people love, the objection that isn't price. If nothing surprised you, you mined too
shallow. Say which sources you'd go deeper on.

Discard before writing: astroturf-flagged quotes, vendor-planted comparisons, quotes
about a different product than they appear to be (common on Amazon variant listings).

## Phase 4: Output

Write files first, then summarize. Data lines and VOC IDs stay in the files, not chat. If `audience.md` or `voc.md` exist, auto-version the
old copy to `./brand/.history/<file>.<YYYY-MM-DD>.md`, then write; show a 3-line summary
of what changed. Update `brand.yaml` timestamps for both files.

**`./brand/voc.md`**: the verbatim language bank. Conforms to
`${CLAUDE_SKILL_DIR}/../start-here/references/schemas/voc.schema.json`. Every quote carries a stable ID so downstream skills
and audience.md can cite it:

```markdown
# Voice of Customer: <brand>
Data: LIVE (47 quotes, 6 sources) · Mined: YYYY-MM-DD · Sources: <list>

## Pains
### <theme name>: frequency 9 · peak intensity 5
- [VOC-P01] "exact quote" · <source_url> · YYYY-MM · intensity 4 · <context>
...
## Desires        (IDs VOC-D..)
## Objections     (IDs VOC-O..)
## Switching Triggers   (IDs VOC-S..; mostly from competitor 1★ reviews)
## Vocabulary     (IDs VOC-V..; exact repeated phrases, with counts; their words vs. industry words)
```

Quote it, don't paraphrase it. That rule binds every skill that reads this file.

**`./brand/audience.md`**: who they are. Every claim cites VOC IDs or a source URL; a
claim with no citation either gets evidence or gets cut:

```markdown
# Audience: <brand>
Data: LIVE (...) · Updated: YYYY-MM-DD

## Segments            (per segment: who they are, JTBD, awareness level + the quote that proves it)
## Pain Language       (top pains ranked by frequency × intensity, table-stakes flagged, citing VOC-P IDs)
## Desires & Buying Triggers
## Objections          (and what evidence would dissolve each)
## Watering Holes      (where they actually talk: the live sources from Phase 1, with which segment lives where)
## Dominant Emotion & Sophistication
## Surprises           (findings that contradict current positioning/assumptions)
```

The `## Pain Language` heading is load-bearing. Other skills read
`audience#pain-language` by anchor.

Then deliver in chat per the output contract: `## AUDIENCE RESEARCH: {Brand}` with one line
of date and what the research is for (no data label); **the 5 most actionable findings** on
one screen (lead pain + its phrase, dominant emotion, sharpest switching trigger, the
headline-ready vocabulary, the biggest surprise), each with one verbatim quote and where it
was said ("Google review, Mar 2026"), never a VOC ID; one **Sources and assumptions** note
in plain words (how many quotes from how many sources, read live on what date; any source
skipped or budget-capped; segment claims that are provisional; what to confirm); **Files
saved** with paths and (new)/(updated) markers; **What's next**.

## Refresh mode

When audience.md/voc.md exist and the user says refresh:

1. Read both files; note `Mined:` date and the sources used.
2. Re-run Phase 2 with a smaller fan-out (3-4 subagents) against the same watering holes
   plus any new competitor, instructing miners to prioritize content **newer than the
   last mine date**.
3. Diff, don't rewrite: classify findings as **NEW** (theme absent from existing files),
   **SHIFTED** (frequency/intensity moved, language changed), or **CONFIRMED** (still
   true, one line, no re-litigation).
4. Append new quotes to voc.md with fresh IDs (never renumber existing ones; downstream
   files cite them); update audience.md sections only where something shifted; version
   the old copies to `.history/` as usual.
5. Chat output leads with NEW and SHIFTED only.

## Interview fallback

No URL, no web access, or the user wants a draft now. Deliver a draft first, questions
last: write `./brand/audience.md` from what you know of the category, labeled `Data:
MODEL KNOWLEDGE (not yet checked against real customers; verify before spending)`, in
the same structure as a Full run so a later run upgrades it in place. Every segment and
pain in it is a hypothesis. End the file and the chat reply with these questions; the
answers turn the draft into evidence:

1. Who buys this, and what's their job title or life situation?
2. What were they doing about the problem before finding you?
3. What's the last thing 2-3 real customers said to you, as close to word-for-word as you
   can get?
4. Why do the people who *don't* buy say no?
5. Where did your best customers say they heard about you or hang out online?
6. What's the one belief about your market you'd bet money on that you've never verified?

voc.md holds only real words: write it from answers to Q3, marked `source: founder-recall`;
never invent quotes. If the web was the blocker, say in one line that installing DeepSpace
(see Before you start) or allowing WebSearch and WebFetch (`/permissions`), then
re-running, upgrades the draft to mined research.

## Output

Per `${CLAUDE_SKILL_DIR}/../start-here/references/output-format.md`: HEADER / CONTENT / FILES SAVED / WHAT'S NEXT. Files
first, chat second. Append one line per file to `./brand/assets.md`. One optional
one-line ask at most ("If a finding turns out wrong in market, tell
/performance-review"). No feedback interview.

**What's next** (pick 2-4 that fit the situation):

- `/positioning-angles`: the VoC white space + switching triggers feed angle generation
  directly (~15 min)
- `/direct-response-copy`: voc.md Vocabulary section is the headline bank; copy can now
  quote, not invent (~15 min)
- `/lead-magnet`: the top problem-aware pain usually names the magnet (~10 min)
- `/brand-voice`: if vocabulary mining showed the brand speaks industry while customers
  speak plain (~10 min)

## When the user edits your work

Apply the edit, then make it stick: save a gold case to `./brand/gold/<this skill>/` and
one to three yes/no checks to `./brand/checks.md`, and confirm in one line. Before handing
over any work, answer the checks the context block loaded, silently, and fix every no.
How: `${CLAUDE_SKILL_DIR}/../start-here/references/taste-loop.md`.
