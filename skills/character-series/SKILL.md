---
name: character-series
description: "Character series made with DeepSpace. Characters who come back, episode after episode. Your agent designs a cast once, keeps every face consistent across shots, writes the episode, voices each character and cuts it together. Episode two remembers episode one. Styles: Fruit Love Island, Pet micro-drama, Anime series, 3D animated short. Use when the user asks for character series or any of these styles."
---

# Character series

Your agent designs a cast once, keeps every face consistent across shots, writes the episode, voices each character and cuts it together. Episode two remembers episode one.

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
| Fruit Love Island | Reality-show drama, starring fruit | [styles/fruit-love-island/skills/dramake/SKILL.en.md](styles/fruit-love-island/skills/dramake/SKILL.en.md) | Make episode one of a Fruit Love Island series: three fruit, one villa, end on a cliffhanger. |
| Pet micro-drama | Cats and dogs with plot twists | [styles/pet-micro-drama/skills/dramake/SKILL.en.md](styles/pet-micro-drama/skills/dramake/SKILL.en.md) | Make a 60-second pet micro-drama where the cat frames the dog for a broken vase. |
| Anime series | Episodic anime with subtitles | [styles/anime-series/skills/storyboard-to-short-film/SKILL.md](styles/anime-series/skills/storyboard-to-short-film/SKILL.md) | Make episode one of an anime series about a girl who finds a talking sword. |
| 3D animated short | Pixar-style characters | [styles/3d-animated-short/skills/storyboard-to-short-film/SKILL.md](styles/3d-animated-short/skills/storyboard-to-short-film/SKILL.md) | Make a Pixar-style 3D short about a robot who wants to be a chef. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
