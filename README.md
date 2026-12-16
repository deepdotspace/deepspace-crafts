# DeepSpace Crafts

Thirteen crafts for your agent, each an agent skill that makes things: story videos, character series, presenter videos, product videos, clips and dubbing, product photos, graphics and decks, websites, 3D and games, leads, search ranking, research, and voice and music.

Each skill is a short router. Its description names what it makes and its styles, so the agent loads it at the right moment. The router then points the agent at one style, such as Kurzgesagt or Vox explainer under `story-videos`, and the agent reads that style's own SKILL.md. Only the 13 router descriptions sit in the agent's context; a style loads only when it is used.

Every style is an open-source skill by another author, adapted by DeepSpace so that its model and data calls run through `deepspace integrations invoke`. The user needs a DeepSpace account and no fal, OpenAI, ElevenLabs, Apify or other provider keys. Usage is billed to their DeepSpace account at the provider's cost.

## Install

```bash
npx skills add deepdotspace/deepspace-crafts
npm install -g deepspace && deepspace auth login
```

The styles call a global `deepspace` command, so install the CLI globally rather than running it through `npx`. `skills add` asks which agents to install for. Add `-a claude-code -y` to skip the questions, or `-s story-videos` to install one craft. Claude Code reads them from `.claude/skills/`.

A few styles need more than the CLI, and say so in their own SKILL.md: Cinematic ad needs the SuperCMO MCP server (public at https://github.com/deepdotspace/skill-supercmohq-supercmo-skills), and 3D scene needs Blender, a GPU and about $150 of generation per scene.

## Layout

```
skills/<craft>/SKILL.md                  router: Before you start, then a table of styles
skills/<craft>/styles/<style>/           the author's skill at a pinned commit, with its LICENSE
styles.json                              every style: fork, upstream, skill path, commit, licence, size, or why it was skipped
scripts/sources.json                     which fork skill backs each style (edit this)
scripts/sync.py                          rebuilds skills/ and styles.json (run this)
```

A style folder is a sparse copy of the author's repo: the repo's own layout, holding only the files the style needs. A one-folder skill sits at its repo path, for example `styles/ugc-ad/skills/ugc/SKILL.md` next to `styles/ugc-ad/skills/genmedia/`. So paths from the repo root, relative links and `${CLAUDE_PLUGIN_ROOT}` resolve inside the style folder just as they do in the author's repo. The router links to the right SKILL.md.

## How sync works

This section is for DeepSpace maintainers. Each style's changes are made in a DeepSpace fork of the author's repo; the forks are internal, so `styles.json` names them only as a record of where each style came from. Never edit `skills/` or `styles.json` by hand. Fix a skill in its fork, then re-run sync from the skills library checkout:

```bash
python3 scripts/sync.py --library /path/to/skills-library
```

It needs only Python 3.12 or later and git. For each style in the library's `site/caps.json` it looks up the fork skill in `scripts/sources.json`, checks that the library's `forks/manifest.json` lists that style under the same fork, and copies the skill folder plus the paths in `also` (minus `exclude`) from the fork's HEAD commit. It never reads the working tree, so uncommitted edits in a fork don't ship. It also copies the fork's LICENSE, NOTICE and third-party files, writes the 13 routers, and records everything in `styles.json`. `entry` picks a file other than SKILL.md for the router to link, such as Dramake's English `SKILL.en.md`.

A style is skipped, not failed, when:
- its SKILL.md has no DeepSpace "Before you start" block yet (`deepspace auth whoami`), meaning the fork isn't adapted;
- a path in `sources.json` is missing at that commit;
- its files exceed 60 MB (the fork should download big media on demand instead).

Sync prints what it shipped, what it skipped and why, and warnings:
- a fork HEAD that isn't pushed;
- a file a style sends the agent to (a markdown link, a script path, a `${CLAUDE_SKILL_DIR}/../` path, or a sibling skill named in backticks or `Skill("...")`) that the fork has but the copy lacks. Either add it to `also`, or list it in `not_needed` when the style works without it (tests, maintainer docs, optional extras);
- any mention of a private `deepdotspace/skill-*` repo. Only the public SuperCMO fork may be named.

To add a style, add it to `site/caps.json` and the fork to `forks/manifest.json`, map it in `scripts/sources.json`, run sync until it prints no warnings, and commit.

## Licences

The routers and scripts in this repo are by DeepSpace. Everything under `skills/*/styles/` is the work of its original authors, modified by DeepSpace, and stays under the author's licence: each style folder carries the author's LICENSE (and NOTICE or third-party files where the repo has them). A style under Apache-2.0 also has a `CHANGES.md` listing the files DeepSpace modified or added, as section 4(b) of that licence asks. `styles.json` lists the upstream repo, the pinned commit and the detected licence for every style. Today every shipped style is MIT or Apache-2.0.
