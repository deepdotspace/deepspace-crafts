---
name: voice-and-music
description: "Voice and music made with DeepSpace. Songs, podcasts and voiceovers on demand. Your agent writes the lyrics or script, casts the voices, composes the music and sound effects, and masters a track you can publish. Styles: Music video, Song, Podcast, Voiceover and SFX, Voice agent. Use when the user asks for voice and music or any of these styles."
---

# Voice and music

Your agent writes the lyrics or script, casts the voices, composes the music and sound effects, and masters a track you can publish.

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
| Music video | Visuals cut to the beat | [styles/music-video/SKILL.md](styles/music-video/SKILL.md) | Make a music video for this track, cut to the beat. |
| Song | Lyrics, vocals and music | [styles/song/SKILL.md](styles/song/SKILL.md) | Write and produce a 2-minute upbeat song about our product launch. |
| Podcast | Two hosts discuss your docs | [styles/podcast/SKILL.md](styles/podcast/SKILL.md) | Turn these three PDFs into a 10-minute two-host podcast episode. |
| Voiceover and SFX | Narration and sound design | [styles/voiceover-and-sfx/SKILL.md](styles/voiceover-and-sfx/SKILL.md) | Record a voiceover for this script and add sound effects for each scene. |
| Voice agent | Answers the phone for you | [styles/voice-agent/SKILL.md](styles/voice-agent/SKILL.md) | Set up a voice agent that answers calls and books appointments for my clinic. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/`. Paths in its files are relative to the file they appear in. Where a style mentions `${CLAUDE_SKILL_DIR}`, use the folder holding that style's SKILL.md; where it mentions `${CLAUDE_PLUGIN_ROOT}` or the repo root, use `styles/<style>/`. Each style folder keeps its author's LICENSE.
