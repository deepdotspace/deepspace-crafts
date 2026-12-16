---
name: 3d-and-games
description: "3D and games made with DeepSpace. Models, characters and worlds you can play. Your agent turns a sketch or a sentence into 3D models, rigged characters, sprites and sound, then builds them into a game that runs in the browser. Styles: Rigged character, Printable model, Sprites, Pixel art, Browser game, 3D scene. Use when the user asks for 3d and games or any of these styles."
---

# 3D and games

Your agent turns a sketch or a sentence into 3D models, rigged characters, sprites and sound, then builds them into a game that runs in the browser.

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
| Rigged character | Animated and game-ready | [styles/rigged-character/skill/animated-asset/SKILL.md](styles/rigged-character/skill/animated-asset/SKILL.md) | Make a rigged, animated 3D character from this sketch. |
| Printable model | STL for your printer | [styles/printable-model/SKILL.md](styles/printable-model/SKILL.md) | Turn this photo of my dog into a 3D-printable figurine. |
| Sprites | Sprite sheets, every action | [styles/sprites/skills/generate2dsprite/SKILL.md](styles/sprites/skills/generate2dsprite/SKILL.md) | Make a sprite sheet for a knight: idle, run, jump and attack. |
| Pixel art | Isometric pixel worlds | [styles/pixel-art/SKILL.md](styles/pixel-art/SKILL.md) | Make an isometric pixel-art village with ten buildings. |
| Browser game | Playable Three.js game | [styles/browser-game/SKILL.md](styles/browser-game/SKILL.md) | Make a playable browser game where a fox collects stars on floating islands. |
| 3D scene | Objects and environments | [styles/3d-scene/SKILL.md](styles/3d-scene/SKILL.md) | Make a 3D scene of a cosy cabin interior I can use in a game. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/`. Paths in its files are relative to the file they appear in. Where a style mentions `${CLAUDE_SKILL_DIR}`, use the folder holding that style's SKILL.md; where it mentions `${CLAUDE_PLUGIN_ROOT}` or the repo root, use `styles/<style>/`. Each style folder keeps its author's LICENSE.
