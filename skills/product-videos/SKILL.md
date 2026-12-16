---
name: product-videos
description: "Product videos made with DeepSpace. Your product, shot like a commercial. Point your agent at a product page. It reads it, writes the spot, generates the shots, adds a voiceover and music, and returns a finished ad. Styles: Cinematic ad, Launch film, Clone a winning ad, Motion graphics, Chat-style ad, Property tour. Use when the user asks for product videos or any of these styles."
---

# Product videos

Point your agent at a product page. It reads it, writes the spot, generates the shots, adds a voiceover and music, and returns a finished ad.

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
| Cinematic ad | Studio product shots in motion | [styles/cinematic-ad/skills/generating-ad-videos/SKILL.md](styles/cinematic-ad/skills/generating-ad-videos/SKILL.md) | Make a 20-second cinematic ad for the product at this link. |
| Launch film | Big reveal, bold type | [styles/launch-film/SKILL.md](styles/launch-film/SKILL.md) | Make a launch film for our app, built from the screenshots on our site. |
| Clone a winning ad | A new opening, same ad | [styles/clone-a-winning-ad/skills/video/render-hook-replacement/SKILL.md](styles/clone-a-winning-ad/skills/video/render-hook-replacement/SKILL.md) | Swap the opening of our best ad for three new hooks to test, and keep the rest as it is. |
| Motion graphics | Kinetic type and shapes | [styles/motion-graphics/.claude/skills/motion-showreel/SKILL.md](styles/motion-graphics/.claude/skills/motion-showreel/SKILL.md) | Make a 30-second motion graphics video explaining our three main features. |
| Chat-style ad | The story told in messages | [styles/chat-style-ad/skills/video/render-imessage-chat/SKILL.md](styles/chat-style-ad/skills/video/render-imessage-chat/SKILL.md) | Make a chat-style video ad where two friends text about our product. |
| Property tour | A Zillow listing to a walkthrough | [styles/property-tour/skill/SKILL.md](styles/property-tour/skill/SKILL.md) | Turn this Zillow listing into a 45-second room-by-room tour video. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
