---
name: presenter-videos
description: "Presenter videos made with DeepSpace. A face and a voice for any script. Your agent casts a presenter, or uses your own photo and voice, and turns a script into a talking video with natural lip-sync, captions and cuts. Styles: UGC ad, Personal prospect video, AI influencer. Use when the user asks for presenter videos or any of these styles."
---

# Presenter videos

Your agent casts a presenter, or uses your own photo and voice, and turns a script into a talking video with natural lip-sync, captions and cuts.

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
| UGC ad | Selfie-style creator testimonial | [styles/ugc-ad/ugc/SKILL.md](styles/ugc-ad/ugc/SKILL.md) | Make a 30-second UGC ad of a creator unboxing our running shoes and loving them. |
| Personal prospect video | One video per lead, their name in it | [styles/personal-prospect-video/reels-creator/SKILL.md](styles/personal-prospect-video/reels-creator/SKILL.md) | Make a 45-second personal video for each of these 50 leads, saying their name and company. |
| AI influencer | A recurring on-camera persona | [styles/ai-influencer/character-design/SKILL.md](styles/ai-influencer/character-design/SKILL.md) | Create a recurring AI presenter for our brand and make her first video about our launch. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/`. Paths in its files are relative to the file they appear in. Where a style mentions `${CLAUDE_SKILL_DIR}`, use the folder holding that style's SKILL.md; where it mentions `${CLAUDE_PLUGIN_ROOT}` or the repo root, use `styles/<style>/`. Each style folder keeps its author's LICENSE.
