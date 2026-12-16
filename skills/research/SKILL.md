---
name: research
description: "Research made with DeepSpace. A week of research, sourced, by morning. Your agent searches the web, Reddit, TikTok, reviews and app stores, reads what it finds, and writes a report where every claim links to its source. Styles: Trend report, Competitor intel, Competitor ads, Voice of customer, Product research. Use when the user asks for research or any of these styles."
---

# Research

Your agent searches the web, Reddit, TikTok, reviews and app stores, reads what it finds, and writes a report where every claim links to its source.

## Before you start

Check that the DeepSpace CLI is installed and signed in:

```bash
deepspace auth whoami
```

If that fails, ask the user to run:

```bash
npm install -g deepspace
deepspace auth login
```

Every model and data call runs through DeepSpace (`deepspace integrations invoke ...`) and is billed to the user's DeepSpace account at the provider's cost, so they need no fal, OpenAI, ElevenLabs, Apify or other provider keys.

## Styles

| Style | Looks like | Read next | Example prompt |
|---|---|---|---|
| Trend report | What people said this month | [styles/trend-report/SKILL.md](styles/trend-report/SKILL.md) | What did people on Reddit and TikTok say about cold brew in the last 30 days? |
| Competitor intel | Pricing, launches, reviews | [styles/competitor-intel/SKILL.md](styles/competitor-intel/SKILL.md) | Write a competitor report on our top five rivals: pricing, launches and reviews. |
| Competitor ads | Every ad they run | [styles/competitor-ads/SKILL.md](styles/competitor-ads/SKILL.md) | Collect every ad our three biggest competitors are running, and what they test. |
| Voice of customer | Their words, from reviews | [styles/voice-of-customer/audience-research/SKILL.md](styles/voice-of-customer/audience-research/SKILL.md) | Read 2,000 reviews of cold brew makers and tell me what buyers love and hate, in their words. |
| Product research | What sells, and why | [styles/product-research/SKILL.md](styles/product-research/SKILL.md) | Find ten kitchen products selling fast on Amazon this month, and why. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/`. Paths in its files are relative to the file they appear in. Where a style mentions `${CLAUDE_SKILL_DIR}`, use the folder holding that style's SKILL.md; where it mentions `${CLAUDE_PLUGIN_ROOT}` or the repo root, use `styles/<style>/`. Each style folder keeps its author's LICENSE.
