---
name: graphics
description: "Graphics and decks made with DeepSpace. Infographics, carousels and decks that look designed. Give your agent an article, notes or data. It plans the layout and renders every panel with real lettering, so the result reads like a designer made it. Styles: Infographic, Carousel, Slide deck, Knowledge comic, Brand kit. Use when the user asks for graphics and decks or any of these styles."
---

# Graphics and decks

Give your agent an article, notes or data. It plans the layout and renders every panel with real lettering, so the result reads like a designer made it.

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
| Infographic | One dense, beautiful page | [styles/infographic/baoyu-infographic/SKILL.md](styles/infographic/baoyu-infographic/SKILL.md) | Turn this article into a one-page infographic. |
| Carousel | 10 swipeable cards | [styles/carousel/baoyu-xhs-images/SKILL.md](styles/carousel/baoyu-xhs-images/SKILL.md) | Turn this blog post into a 10-card Instagram carousel. |
| Slide deck | A designed presentation | [styles/slide-deck/SKILL.md](styles/slide-deck/SKILL.md) | Turn these notes into a 12-slide designed pitch deck. |
| Knowledge comic | Explain it as a comic | [styles/knowledge-comic/baoyu-comic/SKILL.md](styles/knowledge-comic/baoyu-comic/SKILL.md) | Explain how vaccines work as a four-page comic. |
| Brand kit | Logo, palette, mock-ups | [styles/brand-kit/SKILL.md](styles/brand-kit/SKILL.md) | Design a brand kit for my coffee shop: logo, palette, type and mock-ups. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/`. Paths in its files are relative to the file they appear in. Where a style mentions `${CLAUDE_SKILL_DIR}`, use the folder holding that style's SKILL.md; where it mentions `${CLAUDE_PLUGIN_ROOT}` or the repo root, use `styles/<style>/`. Each style folder keeps its author's LICENSE.
