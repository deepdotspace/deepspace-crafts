---
name: 3d-and-games
description: "3D and games made with DeepSpace. Models, characters and sprites for your game. Your agent turns a sketch, a photo or a sentence into 3D models, rigged characters, sprite sheets, pixel props, printable figurines and photoreal scenes, ready for your game or your printer. Styles: Rigged character, Printable model, Sprites, Pixel art, Browser game, 3D scene. Use when the user asks for 3d and games or any of these styles."
---

# 3D and games

Your agent turns a sketch, a photo or a sentence into 3D models, rigged characters, sprite sheets, pixel props, printable figurines and photoreal scenes, ready for your game or your printer.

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
| Printable model | STL for your printer | [styles/printable-model/skills/image-to-sculpt/SKILL.md](styles/printable-model/skills/image-to-sculpt/SKILL.md) | Turn this photo of my dog into a 3D-printable figurine. |
| Sprites | Sprite sheets, every action | [styles/sprites/skills/generate2dsprite/SKILL.md](styles/sprites/skills/generate2dsprite/SKILL.md) | Make a sprite sheet for a knight: idle, run, jump and attack. |
| Pixel art | Rotatable fake-3D pixel props | [styles/pixel-art/skills/sprite-stacking/SKILL.md](styles/pixel-art/skills/sprite-stacking/SKILL.md) | Make a rotatable pixel-art food truck I can spin in my top-down game. |
| Browser game | Game-ready 3D models for Three.js | [styles/browser-game/skills/threejs-3d-generator/SKILL.md](styles/browser-game/skills/threejs-3d-generator/SKILL.md) | Make game-ready 3D models of a fox, a floating island and a star pickup for my Three.js game. |
| 3D scene | Photoreal Blender sets, about $150 each, needs Blender and a GPU | [styles/3d-scene/SKILL.md](styles/3d-scene/SKILL.md) | Make a photoreal 3D scene of a cosy cabin interior at night, with a few cinematic shots. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
