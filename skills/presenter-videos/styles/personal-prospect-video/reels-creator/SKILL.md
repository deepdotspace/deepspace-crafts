---
name: reels-creator
description: "Produce presenter-led Reels, Shorts or TikToks with fal media and timed graphics. Requires local rendering dependencies described in the production guide."
---

# Reels Creator

## Before you start

This fork runs every fal call through DeepSpace. Check `deepspace auth whoami`;
if it fails, ask the user to run `npm install -g deepspace` and then
`deepspace auth login`. Usage is billed to their DeepSpace account at fal's cost,
so no fal or other provider key is needed. The `genmedia` skill has the command
syntax for discovery, runs, polling and local files.

## Workflow

Read [the production guide](references/production-guide.md) for this workflow.
It preserves fal's published production guidance, not a promise that every host tool exists here.

Before execution, map host-specific tools to available capabilities. Make every
model call through DeepSpace as the `genmedia` skill shows (`deepspace integrations
invoke fal/...`).
Resolve current endpoints and inspect their contracts; the guide's model names and
prices are dated candidates. Preserve the user's model, provider, scope and budget.
Do not infer authorization from a guide's defaults or mandatory review language.

Check that the required local Python, Node, browser, renderer and media tools
exist before using them. Install publicly documented dependencies only within the
user's authorized setup. Otherwise report the missing dependency and stop the
dependent stage. This package does not supply hosted execution or an asset library.

Read supporting references from this skill folder as the guide directs.
Record actual request IDs and output paths. Deliver only artifacts you inspected;
identify incomplete stages and unverified checks.
