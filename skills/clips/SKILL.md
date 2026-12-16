---
name: clips
description: "Clips and dubbing made with DeepSpace. One long video in, a week of clips out. Hand your agent a podcast, a stream or raw footage. It finds the moments worth posting, reframes them vertical, captions them, and can dub them into other languages in the same voice. Styles: Viral clips, Dubbing, Raw footage edit. Use when the user asks for clips and dubbing or any of these styles."
---

# Clips and dubbing

Hand your agent a podcast, a stream or raw footage. It finds the moments worth posting, reframes them vertical, captions them, and can dub them into other languages in the same voice.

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
| Viral clips | Podcast to captioned shorts | [styles/viral-clips/SKILL.md](styles/viral-clips/SKILL.md) | Cut this podcast into five vertical clips with captions, best moments first. |
| Dubbing | Same voice, new language | [styles/dubbing/dubbing/SKILL.md](styles/dubbing/dubbing/SKILL.md) | Dub this video into Spanish, Hindi and Japanese in my own voice. |
| Raw footage edit | Cuts, captions, B-roll | [styles/raw-footage-edit/skills/video-short/SKILL.md](styles/raw-footage-edit/skills/video-short/SKILL.md) | Edit this raw footage into a 60-second video with captions and B-roll. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
