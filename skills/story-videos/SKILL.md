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
| Stickman | Hand-drawn stick figures, 20 looks | [styles/stickman/SKILL.md](styles/stickman/SKILL.md) | Make a 60-second stickman video about how coffee took over the world. |
| Vox explainer | Collage, archive photos, bold maps | [styles/vox-explainer/SKILL.md](styles/vox-explainer/SKILL.md) | Make a Vox-style explainer on why cities are running out of water. |
| Kurzgesagt | Flat vector science, soft glow | [styles/kurzgesagt/SKILL.md](styles/kurzgesagt/SKILL.md) | Make a Kurzgesagt-style video about what happens when you fall into a black hole. |
| Zack D Films | 3D curiosity shorts | [styles/zack-d-films/SKILL.md](styles/zack-d-films/SKILL.md) | Make a Zack D Films style 3D short about what happens inside your body when you crack your knuckles. |
| Baldy POV | Second-person cartoon stories | [styles/baldy-pov/SKILL.md](styles/baldy-pov/SKILL.md) | Make a Baldy POV story: you inherit a failing bakery and turn it into an empire. |
| Every rank | Your life from intern to CEO | [styles/every-rank/SKILL.md](styles/every-rank/SKILL.md) | Make an "every rank" video: your life at every level of a startup, intern to CEO. |
| Whiteboard | A hand draws it as you listen | [styles/whiteboard/SKILL.md](styles/whiteboard/SKILL.md) | Make a whiteboard explainer of how compound interest works. |
| Documentary | Narrated long-form, archive feel | [styles/documentary/SKILL.md](styles/documentary/SKILL.md) | Make a 10-minute narrated documentary about the race to build the first airplane. |
| Paper cut | Layered paper, stop-motion feel | [styles/paper-cut/skills/papercut-explainer/SKILL.md](styles/paper-cut/skills/papercut-explainer/SKILL.md) | Make a paper-cut style reel about how tea travelled from China to Britain. |
| History maps | Borders and armies on the move | [styles/history-maps/.claude/skills/make-vox/SKILL.md](styles/history-maps/.claude/skills/make-vox/SKILL.md) | Make an animated map video of how the Roman Empire grew and fell. |

## How to use a style

If the user named a style, use it. Otherwise pick the closest one to their request, or offer these styles and let them choose. Then read that style's SKILL.md and follow it exactly.

Each style is an author's skill copied into `styles/<style>/`. Paths in its files are relative to the file they appear in. Where a style mentions `${CLAUDE_SKILL_DIR}`, use the folder holding that style's SKILL.md; where it mentions `${CLAUDE_PLUGIN_ROOT}` or the repo root, use `styles/<style>/`. Each style folder keeps its author's LICENSE.
