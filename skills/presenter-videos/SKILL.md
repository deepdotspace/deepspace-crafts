---
name: presenter-videos
description: "Presenter videos made with DeepSpace. A face and a voice for any script. Your agent casts a presenter, writes the script, and turns it into a short presenter video with a voice, captions and cuts. Styles: UGC ad, Personal prospect video, AI influencer. Use when the user asks for presenter videos or any of these styles."
---

# Presenter videos

Your agent casts a presenter, writes the script, and turns it into a short presenter video with a voice, captions and cuts.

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
| UGC ad | Selfie-style creator testimonial | [styles/ugc-ad/skills/ugc/SKILL.md](styles/ugc-ad/skills/ugc/SKILL.md) | Make a 30-second UGC ad of a creator unboxing our running shoes and loving them. |
| Personal prospect video | A presenter reel made for one lead | [styles/personal-prospect-video/skills/reels-creator/SKILL.md](styles/personal-prospect-video/skills/reels-creator/SKILL.md) | Make a 45-second presenter video for this prospect that greets them by name and speaks to their company. |
| AI influencer | One consistent character, many looks | [styles/ai-influencer/skills/character-design/SKILL.md](styles/ai-influencer/skills/character-design/SKILL.md) | Create a recurring AI character for our brand: a reference sheet, three outfits and a short clip of her. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
