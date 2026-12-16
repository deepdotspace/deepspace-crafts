---
name: product-videos
description: "Product videos made with DeepSpace. Your product, shot like a commercial. Point your agent at a product page. It reads it, writes the spot, generates the shots, adds a voiceover and music, and returns an ad cut for every placement. Styles: Cinematic ad, Launch film, Clone a winning ad, Motion graphics, Chat-style ad, Property tour. Use when the user asks for product videos or any of these styles."
---

# Product videos

Point your agent at a product page. It reads it, writes the spot, generates the shots, adds a voiceover and music, and returns an ad cut for every placement.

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
| Cinematic ad | Studio product shots in motion | [styles/cinematic-ad/SKILL.md](styles/cinematic-ad/SKILL.md) | Make a 20-second cinematic ad for the product at this link. |
| Launch film | Big reveal, bold type | [styles/launch-film/SKILL.md](styles/launch-film/SKILL.md) | Make a launch film for our app, built from the screenshots on our site. |
| Clone a winning ad | Same structure, your product | [styles/clone-a-winning-ad/SKILL.md](styles/clone-a-winning-ad/SKILL.md) | Take this competitor ad and remake it with our product and brand. |
| Motion graphics | Kinetic type and shapes | [styles/motion-graphics/motion-showreel/SKILL.md](styles/motion-graphics/motion-showreel/SKILL.md) | Make a 30-second motion graphics video explaining our three main features. |
| Chat-style ad | The story told in messages | [styles/chat-style-ad/SKILL.md](styles/chat-style-ad/SKILL.md) | Make a chat-style video ad where two friends text about our product. |
| Property tour | Listing photos to a walkthrough | [styles/property-tour/SKILL.md](styles/property-tour/SKILL.md) | Turn these 20 listing photos into a 45-second property tour video. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/`. Paths in its files are relative to the file they appear in. Where a style mentions `${CLAUDE_SKILL_DIR}`, use the folder holding that style's SKILL.md; where it mentions `${CLAUDE_PLUGIN_ROOT}` or the repo root, use `styles/<style>/`. Each style folder keeps its author's LICENSE.
