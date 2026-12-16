---
name: ecommerce-product-photography
description: "Create a consistent fal e-commerce product photo set from real SKU references. Deliver verified hero, detail and lifestyle images with accurate packaging and channel exports."
---

# E-commerce product photography

Make a consistent product photo set with the real SKU as the identity source.

## Before you start

This fork runs every fal call through DeepSpace. Check `deepspace auth whoami`;
if it fails, ask the user to run `npm install -g deepspace` and then
`deepspace auth login`. Usage is billed to their DeepSpace account at fal's cost,
so no fal or other provider key is needed. The `genmedia` skill has the command
syntax for discovery, runs, polling and local files.

## Product lock and production

Collect SKU IDs, front/back/detail references, dimensions, material, true color,
logo/label assets, shot list, channel requirements and budget. Separate product
identity edits from deterministic crop, color and export corrections.

1. Map each output to a SKU and reference. Never invent a back view, ingredient
   label, certification or physical feature absent from the supplied sources.
2. Produce one hero against a suitable background with a currently accessible
   reference-edit model. Inspect its reference fields and image size contract first.
3. Compare the result with the source: silhouette, proportions, cap, seams, material,
   label spelling and logo placement. Preserve true color rather than an attractive recolor.
4. Derive detail and lifestyle scenes from the approved reference. Keep scale and
   light direction plausible. Treat hands, reflections and transparent packaging as
   separate fidelity risks. Do not scale up a false product detail for a close-up.
5. For pure white/cutout delivery, use a current matting operation where needed
   and deterministic composition. Keep contact
   shadows only when the channel permits them. Check current marketplace image rules.
6. Export requested dimensions, color space and format. Keep a clean master before
   channel crops. Apply the same crop margins and visual product scale across SKUs.

## Acceptance and delivery

Deliver per-SKU folders, hero/detail/lifestyle files, a contact sheet and manifest.
Measure dimensions, background/alpha, crop margins and file sizes. Inspect every
label and product feature against the real reference. Reject drift before batch
expansion. Identify any SKU or view that lacks a sufficient reference.

## Execution and specialist guidance

Use the `genmedia` skill for current model discovery, input contracts, prices,
execution through DeepSpace and request recovery. Preserve the user's selected
provider, model, inputs, output count and spending limits.

The production checks above work without another domain skill. If a specialist
stage needs more guidance, read the matching skill in this library (for example
`fal-media`, `model-routing` or `fal-prompting`; `fal-media` is written for fal MCP clients, so in this fork run its model calls the `genmedia` way) and only its needed references. Reuse guidance
already read. Report any stage that cannot be completed or verified. Do not invent
a model, privileged host tool or unavailable renderer to fill the gap.

Keep a manifest of sources, endpoint, actual inputs, request ID, result URL, local
file and QA findings. Inspect delivered artifacts and report unverified checks.

## Terminal execution

Read the [production-plan guide](../genmedia/references/production-plans.md)
and copy this skill's [example stage plan](assets/plan.json). The guide describes
explicit submission through DeepSpace, state files and recovery.
