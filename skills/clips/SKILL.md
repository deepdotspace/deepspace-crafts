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
| Dubbing | Same voice, new language | [styles/dubbing/SKILL.md](styles/dubbing/SKILL.md) | Dub this video into Spanish, Hindi and Japanese in my own voice. |
| Raw footage edit | Cuts, captions, B-roll | [styles/raw-footage-edit/SKILL.md](styles/raw-footage-edit/SKILL.md) | Edit this raw footage into a 60-second video with captions and B-roll. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/`. Paths in its files are relative to the file they appear in. Where a style mentions `${CLAUDE_SKILL_DIR}`, use the folder holding that style's SKILL.md; where it mentions `${CLAUDE_PLUGIN_ROOT}` or the repo root, use `styles/<style>/`. Each style folder keeps its author's LICENSE.
