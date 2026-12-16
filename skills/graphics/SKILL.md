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
| Infographic | One dense, beautiful page | [styles/infographic/skills/baoyu-infographic/SKILL.md](styles/infographic/skills/baoyu-infographic/SKILL.md) | Turn this article into a one-page infographic. |
| Carousel | 10 swipeable cards | [styles/carousel/skills/baoyu-xhs-images/SKILL.md](styles/carousel/skills/baoyu-xhs-images/SKILL.md) | Turn this blog post into a 10-card Instagram carousel. |
| Slide deck | A designed presentation | [styles/slide-deck/skills/ppt-master/SKILL.md](styles/slide-deck/skills/ppt-master/SKILL.md) | Turn these notes into a 12-slide designed pitch deck. |
| Knowledge comic | Explain it as a comic | [styles/knowledge-comic/skills/baoyu-comic/SKILL.md](styles/knowledge-comic/skills/baoyu-comic/SKILL.md) | Explain how vaccines work as a four-page comic. |
| Brand kit | Logo, palette, mock-ups | [styles/brand-kit/higgsfield-brandkit/SKILL.md](styles/brand-kit/higgsfield-brandkit/SKILL.md) | Design a brand kit for my coffee shop: logo, palette, type and mock-ups. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
