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
| Music video | Visuals cut to the beat | [styles/music-video/.claude/skills/motion-graphics-music-video/SKILL.md](styles/music-video/.claude/skills/motion-graphics-music-video/SKILL.md) | Make a music video for this track, cut to the beat. |
| Song | Lyrics, vocals and music | [styles/song/skills/minimax-music-gen/SKILL.md](styles/song/skills/minimax-music-gen/SKILL.md) | Write and produce a 2-minute upbeat song about our product launch. |
| Podcast | Two hosts discuss your docs | [styles/podcast/skills/elevenlabs/SKILL.md](styles/podcast/skills/elevenlabs/SKILL.md) | Turn these three PDFs into a 10-minute two-host podcast episode. |
| Voiceover and SFX | Narration and sound design | [styles/voiceover-and-sfx/text-to-speech/SKILL.md](styles/voiceover-and-sfx/text-to-speech/SKILL.md) | Record a voiceover for this script and add sound effects for each scene. |
| Voice agent | Talks with visitors on your site | [styles/voice-agent/agents/SKILL.md](styles/voice-agent/agents/SKILL.md) | Set up a voice agent that answers questions about my clinic, on a web page patients can talk to. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
