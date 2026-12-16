---
name: search-ranking
description: "Search ranking made with DeepSpace. Rank on Google, and get named by AI. Your agent crawls your site, pulls live rankings and backlinks, checks how often AI assistants mention you, and returns a fix list ordered by impact. Styles: SEO audit, AI search visibility, Keyword research. Use when the user asks for search ranking or any of these styles."
---

# Search ranking

Your agent crawls your site, pulls live rankings and backlinks, checks how often AI assistants mention you, and returns a fix list ordered by impact.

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
| SEO audit | Technical, content, links | [styles/seo-audit/skills/seo-audit/SKILL.md](styles/seo-audit/skills/seo-audit/SKILL.md) | Run an SEO audit of mybrand.com and give me the ten fixes that matter most. |
| AI search visibility | Are AI assistants naming you | [styles/ai-search-visibility/SKILL.md](styles/ai-search-visibility/SKILL.md) | Check how often ChatGPT, Perplexity and Gemini recommend mybrand.com for "cold brew kit". |
| Keyword research | What to write next | [styles/keyword-research/SKILL.md](styles/keyword-research/SKILL.md) | Find the 30 keywords mybrand.com could rank for this quarter, easiest first. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/`. Paths in its files are relative to the file they appear in. Where a style mentions `${CLAUDE_SKILL_DIR}`, use the folder holding that style's SKILL.md; where it mentions `${CLAUDE_PLUGIN_ROOT}` or the repo root, use `styles/<style>/`. Each style folder keeps its author's LICENSE.
