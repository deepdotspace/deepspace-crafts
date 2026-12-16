---
name: story-videos
description: "Story videos made with DeepSpace. Any topic, told as a narrated film. Give your agent a topic or a script. It writes the scenes, draws every frame in the style you pick, animates them, records the narration and music, and hands back a finished video. Styles: Stickman, Vox explainer, Kurzgesagt, Zack D Films, Baldy POV, Every rank, Whiteboard, Documentary, Paper cut, History maps. Use when the user asks for story videos or any of these styles."
---

# Story videos

Give your agent a topic or a script. It writes the scenes, draws every frame in the style you pick, animates them, records the narration and music, and hands back a finished video.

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
| Stickman | Hand-drawn stick figures, 20 looks | [styles/stickman/skills/directing-stickman-videos/SKILL.md](styles/stickman/skills/directing-stickman-videos/SKILL.md) | Make a 60-second stickman video about how coffee took over the world. |
| Vox explainer | Collage, archive photos, bold maps | [styles/vox-explainer/SKILL.md](styles/vox-explainer/SKILL.md) | Make a Vox-style explainer on why cities are running out of water. |
| Kurzgesagt | Flat vector science, soft glow | [styles/kurzgesagt/SKILL.md](styles/kurzgesagt/SKILL.md) | Make a Kurzgesagt-style video about what happens when you fall into a black hole. |
| Zack D Films | 3D character listicle ads | [styles/zack-d-films/skills/video/render-3d-character-explainer/SKILL.md](styles/zack-d-films/skills/video/render-3d-character-explainer/SKILL.md) | Make a Zack D Films style 3D ad: five types of people at the gym, each as a character, ending on our protein shake. |
| Baldy POV | A "you" story told over stills | [styles/baldy-pov/higgsfield-faceless-video/SKILL.md](styles/baldy-pov/higgsfield-faceless-video/SKILL.md) | Make a Baldy POV picture story: you inherit a failing bakery and turn it into an empire. |
| Every rank | Every level, told over stills | [styles/every-rank/higgsfield-faceless-video/SKILL.md](styles/every-rank/higgsfield-faceless-video/SKILL.md) | Make an "every rank" picture story: your life at every level of a startup, intern to CEO. |
| Whiteboard | A hand draws it as you listen | [styles/whiteboard/skills/sweety-handdraw-video/SKILL.md](styles/whiteboard/skills/sweety-handdraw-video/SKILL.md) | Make a whiteboard explainer of how compound interest works. |
| Documentary | Narrated long-form, archive feel | [styles/documentary/higgsfield-faceless-video/SKILL.md](styles/documentary/higgsfield-faceless-video/SKILL.md) | Make a 10-minute narrated documentary about the race to build the first airplane. |
| Paper cut | Layered paper, stop-motion feel | [styles/paper-cut/skills/papercut-explainer/SKILL.md](styles/paper-cut/skills/papercut-explainer/SKILL.md) | Make a paper-cut style reel about how tea travelled from China to Britain. |
| History maps | Borders and armies on the move | [styles/history-maps/.claude/skills/make-vox/SKILL.md](styles/history-maps/.claude/skills/make-vox/SKILL.md) | Make an animated map video of how the Roman Empire grew and fell. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/` in its repo's own layout, keeping only the files the style needs. So `styles/<style>/` is the repo root: paths from the repo root, paths under `${CLAUDE_PLUGIN_ROOT}`, and relative paths (from the file they appear in) all resolve inside it. `${CLAUDE_SKILL_DIR}` is the folder holding the SKILL.md you are following.

Some styles hand work to another skill by name, such as `product-shots-image-gen` or `Skill("product-shots-image-gen", ...)`. Those skills are not installed on their own: they are folders in the same style, here `styles/studio-photoshoot/skills/product-shots-image-gen/`. Read that folder's SKILL.md and follow it. If the style has no folder for a named skill, that step is optional, so carry on without it.

Each style folder keeps its author's LICENSE, and a style under Apache-2.0 also has a CHANGES.md listing the files DeepSpace modified.
