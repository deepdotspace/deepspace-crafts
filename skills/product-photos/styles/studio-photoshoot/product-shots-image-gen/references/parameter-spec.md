---
name: parameter-spec
description: Single source of truth for every CLI flag and Python keyword argument exposed by generate.py — name, type, default, applicability per model, valid range. Includes the aspect-ratio → gpt-image-2 pixel-size lookup table and the per-caller recommendation table. Loaded by the parent SKILL.md's Execution Procedure Step 0 (argument validation) and Step 3 (effective prompt composition).
---

# Parameter Spec

Every flag of `scripts/generate.py`. The validation function below is the authority — if argparse and this spec disagree, this spec wins.

## Execution Procedure

```
validate_args(args) → effective_args | exit

require args.prompt is non-empty AND len(args.prompt) ≤ 4000
require args.model in {"nano-banana-3", "gpt-image-2"}   (default "nano-banana-3")

if args.aspect_ratio:
    assert args.aspect_ratio in {"1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "4:5", "5:4", "21:9"}

if args.model == "gpt-image-2":
    args.size = args.size OR OPENAI_SIZE_BY_RATIO[args.aspect_ratio] OR "1024x1024"
    assert args.n >= 1
# nano-banana-3 ignores --size and --n; it uses --aspect-ratio and --resolution

for path in args.reference_image:
    assert path.exists() AND path.is_file()

return args
```

```
lookup_caller_defaults(caller_skill: str, surface: str) → flag_dict

# Recommended invocation flags per skills caller / surface combination.
# Returns a dict of flag → value that can be passed straight to generate.py.
# See "Model-Specific Defaults" table below.
# Called by SKILL.md Execution Procedure Step 0a, immediately after validate_args.
```

```
generate_image(prompt, model, [aspect_ratio], [negative_prompt],
               [reference_images], [output_path]) → file_path

# Implemented in scripts/generate.py (main() + generate_openai() / generate_gemini()).
# Top-level entry function for the skill. Covers Step 0 → Step 6 in SKILL.md EP.
# Returns the path of the saved image on disk (PNG for gpt-image-2,
# JPEG for nano-banana-3). Caller treats this path as the canonical artifact.
```

```
compose_prompt(prompt: str, negative_prompt: str) → str

# Implemented in scripts/generate.py:compose_prompt().
# Appends "Avoid: <negative>" to the prompt. Aspect ratio is never put in the
# prompt text: gpt-image-2 gets a pixel size, nano-banana-3 a native field.
```

## CLI Flags

| Flag | Required | Type | Default | Applicability | Notes |
|---|---|---|---|---|---|
| `--prompt` | **yes** | string | — | both models | The text instruction. ≤4000 chars practical limit. |
| `--model` | no | enum | `nano-banana-3` | both models | `nano-banana-3` or `gpt-image-2`; see `references/model-selection.md`. |
| `--aspect-ratio` | no | enum | none | both models | `1:1` / `16:9` / `9:16` / `4:3` / `3:4` / `3:2` / `2:3` / `4:5` / `5:4` / `21:9`. gpt-image-2: mapped to `size`. nano-banana-3: native field. |
| `--size` | no | string `WxH` | `1024x1024` | **gpt-image-2 only** | Explicit pixel dimensions. Overrides `--aspect-ratio`. |
| `--resolution` | no | enum | `2K` | **nano-banana-3 only** | `1K` / `2K` / `4K`. Use `1K` for cheap drafts. |
| `--negative-prompt` | no | string | none | both models | Concepts to avoid. Appended to prompt as `Avoid: …`. No API has a true `negative_prompt` field. |
| `--n` | no | int ≥1 | 1 | **gpt-image-2 only** | Number of variations per call (saved as `<name>-1`, `<name>-2`, …). nano-banana-3 = always 1; loop in caller for multiples. |
| `--reference-image` | no | path (repeatable) | [] | both models | File path(s). Auto-resized to ≤1024px / ≤1MB and sent as data URIs to the fal edit endpoint. |
| `--output` | no | path | `./output-<ts>.<ext>` | both models | Where to save. Extension auto-determined (PNG for gpt-image-2, JPEG for nano-banana-3) when default is used. Parent dirs are created. |

## Aspect Ratio → gpt-image-2 Size Mapping

```
1:1                         → 1024x1024
3:2 / 4:3 / 16:9 / 5:4 / 21:9 → 1536x1024   (landscape)
2:3 / 3:4 / 9:16 / 4:5      → 1024x1536   (portrait)
```

This mapping is intentionally coarse — gpt-image-2 only supports a small set of pixel sizes. For exact pixel dimensions, use `--size` directly.

## Model-Specific Defaults

When called by other product-shots specialists:

| Caller / use case | Recommended flags |
|---|---|
| **Any output that must carry on-image text** (headlines / labels / CTAs / price chips / callout annotations) | `--model gpt-image-2` — overrides any default below. Nano Banana cannot render small text reliably. See `references/model-selection.md` §Decision Tree (text-overlay branch wins). |
| `product-shots-main-image` (Amazon main image, single SKU) | `--model gpt-image-2 --aspect-ratio 1:1` |
| `product-shots-main-image` (secondary as tech-spec callout with labels) | `--model gpt-image-2 --aspect-ratio 1:1 --reference-image <main.jpg>` |
| `product-shots-main-image` (secondary as pure visual variant, no text) | `--model nano-banana-3 --aspect-ratio 1:1 --reference-image <main.jpg>` |
| `product-shots-detail-page` (A+ Hero Banner 21:9) | `--model nano-banana-3 --aspect-ratio 16:9 --reference-image <main.jpg>` |
| `product-shots-detail-page` (A+ standard module 3:2) | `--model nano-banana-3 --aspect-ratio 3:2 --reference-image <main.jpg>` |
| `product-shots-multi-angle` (9-angle model series) | `--model nano-banana-3 --reference-image <model.jpg>` |
| `product-shots-ad-creative` (any platform — UGC, Meta, Google) | `--model gpt-image-2 --aspect-ratio <platform-specific> --reference-image <composition-anchor.jpg>` — ad copy text MUST render legibly, so always gpt-image-2. |
| `product-shots-social-post` (text-bearing — price tag, magazine headline) | `--model gpt-image-2 --aspect-ratio 4:5` |
| `product-shots-social-post` (purely visual Carousel slide, no on-image text) | `--model nano-banana-3 --aspect-ratio 4:5` |
