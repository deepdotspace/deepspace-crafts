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
| AI search visibility | Are AI assistants naming you | [styles/ai-search-visibility/skills/apify-ai-search-visibility-tracker/SKILL.md](styles/ai-search-visibility/skills/apify-ai-search-visibility-tracker/SKILL.md) | Check how often ChatGPT, Perplexity and Gemini recommend mybrand.com for "cold brew kit". |
| Keyword research | What to write next | [styles/keyword-research/seo/dataforseo-serp/SKILL.md](styles/keyword-research/seo/dataforseo-serp/SKILL.md) | Find the 30 keywords mybrand.com could rank for this quarter, easiest first. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
