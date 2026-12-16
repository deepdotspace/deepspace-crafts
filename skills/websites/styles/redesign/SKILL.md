---
name: fal-redesign
description: Upgrade a coded website to award-tier, editorially-crafted design using fal.ai. Takes a local HTML file or a dev-server URL, screenshots it, has a Claude Opus 5.5 vision model write a gpt-image-2 edit prompt, uses openai/gpt-image-2/edit on fal to produce the redesigned reference image, then Claude vision writes a Markdown build-spec with a "Hard constraints" section + a tokens.json. Also supports iterate (screenshot implemented site → delta-spec vs reference) and greenfield generate (brief → mockup → single-file HTML). Invoke when the user says "improve the design", "make it world-class", "redesign this landing page", "upgrade this site", "design pass", or points at a local HTML / dev server for a visual review.
metadata:
 author: fal-ai-community
 version: "0.1.0"
---

# fal-redesign

> **Runtime:** Self-contained Node runtime under `runtime/` (`runtime/bin/fal-site.mjs`). Does things a single model call cannot (puppeteer screenshotting, multi-vision pipeline, file orchestration); every model call goes through `deepspace integrations invoke`. First-time setup: `cd runtime && npm install`. Override the runtime path with `FAL_SITE_RUNTIME=/abs/path`.

`fal-redesign` turns "I coded a site, make it look amazing" into a concrete, implementable design pass.

```
your index.html → screenshot (1920×1200)
screenshot + brand → Claude Opus 5.5 writes a redesign prompt
screenshot + prompt → openai/gpt-image-2/edit → after.png
after.png → Claude Opus 5.5 writes Markdown build-spec + tokens.json
 → returned to Claude Code / Codex
```

The agent reads `after.png` + `changes.md` + `tokens.json`, applies the spec to the real HTML, refreshes, optionally runs `iterate` for a residual pixel-fix pass.

## Before you start

This fork runs every model call through DeepSpace. Check `deepspace auth whoami`; if it fails, ask the user to run `npm install -g deepspace` and then `deepspace auth login`. Usage (Claude and fal) is billed to their DeepSpace account at the provider's cost, so no fal or OpenRouter key is needed. The runtime calls the `deepspace` CLI as a subprocess, so it must be on `PATH`. Optional: to publish the redesigned site, wrap it in an app with `npm create deepspace` and ship it with `deepspace deploy`.

## When to invoke

- User has a local `index.html` or a running dev server and asks to improve the design, make it world-class, redesign, polish, or run a design review.
- User describes a brand/product in freeform text and asks for a fresh site (greenfield mode → `generate`).

Do NOT invoke for:
- Copy-only edits (the skill is visual-design focused).
- Backend, build config, or infra tasks.

## Commands

All four modes are subcommands of the Node runtime. Invoke directly:

### `upgrade`: redesign a coded site
```bash
node runtime/bin/fal-site.mjs upgrade --target <path-or-url> [--context "..."] [--variants N] [--out <dir>]
```

Pass `--variants N` (2-8) to fan out into N distinct design directions in parallel. You get `after-01-<slug>.png`, `after-02-<slug>.png`, plus a `gallery.html` to compare them side-by-side. Pick one, then run `describe` on the chosen PNG to produce its build-spec.

Outputs in `<out>/`:
- `before.png`: current-site screenshot.
- `after.png`: redesigned reference image.
- `edit-prompt.txt`: transformation prompt fed to gpt-image-2.
- `changes.md`: Markdown build-spec with a leading "Hard constraints" section (also echoed to stdout).
- `tokens.json`: design tokens (colors, typography clamps, grid, buttons).

### `describe`: re-run the build-spec on an existing `after.png`
Useful if the first spec was noisy or if you want to iterate on the spec without regenerating the image.
```bash
node runtime/bin/fal-site.mjs describe --after <path/to/after.png> [--out <dir>]
```

### `iterate`: residual pixel-fix pass
After the agent has implemented the spec, screenshot the live site and emit a delta-spec vs the reference.
```bash
node runtime/bin/fal-site.mjs iterate --target <path-or-url> --reference <path/to/after.png> [--out <dir>]
```
Outputs `current.png` + `delta.md`.

### `generate`: greenfield (brief → site)
```bash
node runtime/bin/fal-site.mjs generate --context "<freeform context>" [--variants 4] [--out <dir>]
```

## Required environment

A signed-in DeepSpace CLI (see Before you start). Optional variables:

```bash
export FAL_SITE_MODEL=claude-sonnet-5-5   # Claude model; default claude-opus-5-5 for upgrade
export FAL_SITE_QUALITY=medium            # gpt-image-2 quality for upgrade: low, medium or high (default high)
```

Models used:
- `claude-opus-5-5` (upgrade) and `claude-sonnet-5-5` (generate): through `anthropic/chat-completion` (overridable with `FAL_SITE_MODEL`).
- `openai/gpt-image-2`: greenfield hero + mockup renders.
- `openai/gpt-image-2/edit`: screenshot-to-redesign transformation.
- `fal-ai/flux-2/klein/9b/edit`: image tiles for `implement`.

## Usage pattern for agents

1. **Check DeepSpace.** If `deepspace auth whoami` fails, ask the user to run `npm install -g deepspace` and `deepspace auth login`, and stop.
2. **Pick the mode.**
 - If the user references a file path that exists or a URL (`http://localhost:...`) → `node runtime/bin/fal-site.mjs upgrade`.
 - Otherwise → `node runtime/bin/fal-site.mjs generate`.
3. **Run the script.** Each `upgrade` pass takes 60–180s (1 screenshot + 2 vision calls + 1 image-edit). Emit a brief status to the user before calling.
4. **Surface the result.**
 - Open `after.png` (Read tool) so the user sees the new design.
 - Paste `changes.md` in the chat (or the highlights).
 - Ask: "Want me to implement these changes in `<file>` now?"
5. **If yes, implement.** Read the current file. Apply the spec section by section, obeying the `Hard constraints` verbatim and pulling exact values from `tokens.json`. For imagery in the result grid, look at `after.png` directly and either use `<img>` placeholders at the matching aspect ratio or source stock that matches the mood.
6. **Optional iterate.** After implementation, offer `node runtime/bin/fal-site.mjs iterate --target <file> --reference <after.png>` for a residual delta-spec. Apply deltas, refresh.

## Model notes

- Opus 5.5 handles multi-image reasoning and produces precise design specs. For cheaper runs, set `FAL_SITE_MODEL=claude-sonnet-5-5`.
- `gpt-image-2/edit` is the right primitive because it edits an existing screenshot while preserving legible in-image text, avoid substituting other image models here.

## Runtime details

The skill ships a small Node 18+ runtime under `runtime/` (`puppeteer`, `sharp`). First-time setup: `cd runtime && npm install`. Override the runtime path with `FAL_SITE_RUNTIME=/abs/path`.
