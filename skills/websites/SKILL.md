---
name: websites
description: "Websites made with DeepSpace. Sites that move like film. Your agent generates the key art and the scroll film first, then builds the page around them, so the site has a moment people remember instead of stacked boxes. Styles: Cinematic scroll, Parallax story, 3D how-it-works, Redesign, Character select. Use when the user asks for websites or any of these styles."
---

# Websites

Your agent generates the key art and the scroll film first, then builds the page around them, so the site has a moment people remember instead of stacked boxes.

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

The finished site can be published with `npm create deepspace` and `deepspace deploy`.

## Styles

| Style | Looks like | Read next | Example prompt |
|---|---|---|---|
| Cinematic scroll | The camera moves as you scroll | [styles/cinematic-scroll/skills/scroll-world/SKILL.md](styles/cinematic-scroll/skills/scroll-world/SKILL.md) | Build a cinematic scroll landing page for my coffee brand. |
| Parallax story | Layers part as you scroll | [styles/parallax-story/skills/nano-banana-parallax/SKILL.md](styles/parallax-story/skills/nano-banana-parallax/SKILL.md) | Build a parallax story page that tells our founding story as you scroll. |
| 3D how-it-works | Explode the product in 3D | [styles/3d-how-it-works/skills/exploded-view/SKILL.md](styles/3d-how-it-works/skills/exploded-view/SKILL.md) | Build a page where our product explodes into parts in 3D as you scroll. |
| Redesign | Your site, rebuilt | [styles/redesign/skills/fal-redesign/SKILL.md](styles/redesign/skills/fal-redesign/SKILL.md) | Redesign mybrand.com so it looks premium, and keep all the content. |
| Character select | Pick a hero, game style | [styles/character-select/skills/fal-regenerate-3d/SKILL.md](styles/character-select/skills/fal-regenerate-3d/SKILL.md) | Build a game-style character select page for our team. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
