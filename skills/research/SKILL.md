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
| Trend report | What people said this month | [styles/trend-report/skills/last30days/SKILL.md](styles/trend-report/skills/last30days/SKILL.md) | What did people on Reddit and TikTok say about cold brew in the last 30 days? |
| Competitor intel | Pricing, launches, reviews | [styles/competitor-intel/skills/apify-easy-competitive-intelligence/SKILL.md](styles/competitor-intel/skills/apify-easy-competitive-intelligence/SKILL.md) | Write a competitor report on our top five rivals: pricing, launches and reviews. |
| Competitor ads | Every ad they run | [styles/competitor-ads/skills/apify-ads-intelligence/SKILL.md](styles/competitor-ads/skills/apify-ads-intelligence/SKILL.md) | Collect every ad our three biggest competitors are running, and what they test. |
| Voice of customer | Their words, from reviews | [styles/voice-of-customer/skills/audience-research/SKILL.md](styles/voice-of-customer/skills/audience-research/SKILL.md) | Read 2,000 reviews of cold brew makers and tell me what buyers love and hate, in their words. |
| Product research | What sells, and why | [styles/product-research/skills/apify-ecommerce/SKILL.md](styles/product-research/skills/apify-ecommerce/SKILL.md) | Find ten kitchen products selling fast on Amazon this month, and why. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
