# DeepSpace Crafts

Thirteen crafts for your agent, each an agent skill that makes things: story videos, character series, presenter videos, product videos, clips and dubbing, product photos, graphics and decks, websites, 3D and games, leads, search ranking, research, and voice and music.

Each skill is a short router. Its description names what it makes and its styles, so the agent loads it at the right moment. The router then points the agent at one style, such as Kurzgesagt or Vox explainer under `story-videos`, and the agent reads that style's own SKILL.md. Only the 13 router descriptions sit in the agent's context; a style loads only when it is used.

Every style is an open-source skill by another author, adapted in a private DeepSpace fork so that its model and data calls run through `deepspace integrations invoke`. The user needs a DeepSpace account and no fal, OpenAI, ElevenLabs, Apify or other provider keys. Usage is billed to their DeepSpace account at the provider's cost.

## Install

```bash
npx skills add deepdotspace/deepspace-crafts
npx deepspace auth login
```

`skills add` asks which agents to install for. Add `-a claude-code -y` to skip the questions, or `-s story-videos` to install one craft. Claude Code reads them from `.claude/skills/`.

## Layout

```
skills/<craft>/SKILL.md                  router: Before you start, then a table of styles
skills/<craft>/styles/<style>/           the author's skill, copied at a pinned commit, with its LICENSE
styles.json                              every style: fork, upstream, skill path, commit, licence, size, or why it was skipped
scripts/sources.json                     which fork skill backs each style (edit this)
scripts/sync.py                          rebuilds skills/ and styles.json (run this)
```

A style folder mirrors its fork from the deepest folder that holds everything the skill uses. Most styles are a plain skill folder (`styles/kurzgesagt/SKILL.md`). A style that also needs a sibling skill or shared scripts keeps the fork's layout, for example `styles/ugc-ad/ugc/SKILL.md` next to `styles/ugc-ad/genmedia/`, so the author's relative links keep working. The router links to the right SKILL.md either way.

## How sync works

Never edit `skills/` or `styles.json` by hand. Fix a skill in its fork, then re-run sync here:

```bash
python3 scripts/sync.py            # expects ../site/caps.json and ../forks next to this repo
python3 scripts/sync.py --library /path/to/skills-library
```

It needs only Python 3.12 or later and git. For each style in `site/caps.json` it looks up the fork skill in `scripts/sources.json`, checks that `forks/manifest.json` lists that style under the same fork, and copies the skill folder plus the paths in `also` (minus `exclude`) from the local clone's HEAD commit. It never reads the working tree, so uncommitted edits in a fork don't ship. It also copies the fork's LICENSE, NOTICE and third-party files, writes the 13 routers, and records everything in `styles.json`.

A style is skipped, not failed, when:
- its SKILL.md has no DeepSpace "Before you start" block yet (`deepspace auth whoami`), meaning the fork isn't adapted;
- a path in `sources.json` is missing at that commit;
- its files exceed 60 MB (the fork should download big media on demand instead).

Sync prints what it shipped, what it skipped and why, and warnings such as a fork HEAD that isn't pushed or a SKILL.md link that points outside the copy. To add a style, add it to `site/caps.json` and the fork to `forks/manifest.json`, map it in `scripts/sources.json`, run sync and commit.

## Licences

The routers and scripts in this repo are by DeepSpace. Everything under `skills/*/styles/` is the work of its original authors, modified by DeepSpace, and stays under the author's licence: each style folder carries the fork's LICENSE (and NOTICE or third-party files where the fork has them). `styles.json` lists the upstream repo, the fork, the pinned commit and the detected licence for every style. Today every shipped style is MIT or Apache-2.0.
