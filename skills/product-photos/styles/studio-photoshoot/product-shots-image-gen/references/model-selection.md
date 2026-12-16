---
name: model-selection
description: The image models this skill supports through DeepSpace (Nano Banana 3 and gpt-image-2) plus the routing logic that maps a model and its inputs to a DeepSpace endpoint. Covers which model to default to for each common use case (photorealism / creative / image-to-image / on-image text) and the per-model differences a caller needs to know. Loaded by the parent SKILL.md's Execution Procedure Step 1.
---

# Model Selection

The image models this skill supports, all called through the DeepSpace CLI. This document is the **single source of truth** for which model to use in which scenario.

## Execution Procedure

```
route(model: str, has_reference_images: bool) → DeepSpace endpoint

MODELS = {"nano-banana-3", "gpt-image-2"}

nano-banana-3, text-only    → gemini/generate-image  (model "gemini-nano-banana-3")
nano-banana-3, with refs    → fal/run-model "google/nano-banana-3/edit"
gpt-image-2,   text-only    → fal/run-model "openai/gpt-image-2"
gpt-image-2,   with refs    → fal/run-model "openai/gpt-image-2/edit"
anything else               → argparse rejects it with the supported list
```

```
select_default_model(use_case: str = "general") → model_name

"text-overlay"      → "gpt-image-2"      ← any on-image text (headlines, labels,
                                            CTAs, price chips, callout labels)
"photorealistic"    → "gpt-image-2"
"creative"          → "nano-banana-3"
"image-to-image"    → "nano-banana-3"    ← unless text overlay too,
                                            then "gpt-image-2"
"cost-sensitive"    → "nano-banana-3" with --resolution 1K
"general" (default) → "nano-banana-3"
```

**Trigger detection for `"text-overlay"`** — caller (or prompt-keyword scan)
sees any of: "caption", "headline", "label", "callout", "leader line",
"price tag/chip", "CTA button", "Shop Now", "$<number>", "watermark text",
"sticker overlay", "annotation". When in doubt: if the user prompt
*asks for letters or digits to appear on the image*, use `"text-overlay"`.

## Routing

Auto-derived from the model name and whether `--reference-image` was passed. Never ask the user.

| Model | Text-only endpoint | Image-to-image endpoint | Output |
|---|---|---|---|
| `nano-banana-3` | `gemini/generate-image` | `fal/run-model` → `google/nano-banana-3/edit`, poll `fal/get-result` | JPEG |
| `gpt-image-2` | `fal/run-model` → `openai/gpt-image-2`, poll `fal/get-result` | `fal/run-model` → `openai/gpt-image-2/edit`, poll `fal/get-result` | PNG |

Other models (Seedream, Flux, Qwen image edit and so on) are available on fal through DeepSpace (`deepspace integrations invoke fal/list-models`). Add one by adding an entry to `MODELS` in `scripts/generate.py` and a row here.

## Model Catalogue

| Model | Typical cost | Strength |
|---|---|---|
| **`nano-banana-3`** ⭐ | ≈ $0.04 per 1K text-only image; more at 2K/4K and for edits | Google's Nano Banana 3. All-rounder: strong photorealism, creative output, native image-to-image. **Default for text-free output.** Can garble small on-image text — do NOT use for headlines / labels / CTAs. |
| `gpt-image-2` | billed at OpenAI's actual cost (varies with size and quality) | OpenAI's image model. Excellent prompt adherence. **Required for any on-image text** (headlines, callout labels, price chips, CTA buttons). OpenAI retires it on 2027-02-10; fal also hosts `openai/gpt-image-2.6/sunburst/text-to-image`. |

Costs are what DeepSpace bills at the provider's price; the script prints the cost of every call.

## Decision Tree

```
"What kind of image?"
├─ Image must render readable on-image text  ⭐ CHECK FIRST
│  (headlines, captions, labels, callouts, CTAs, price chips, leader-line
│   annotations, sticker overlays, watermark text)
│    → gpt-image-2  (clean small-text rendering; Nano Banana garbles <30pt text)
│  This rule WINS over any other branch — if the image needs text AND is
│  also photorealistic / image-to-image / creative, still use gpt-image-2.
│  For image-to-image text overlays, pass the caller's reference image;
│  gpt-image-2's edit endpoint preserves composition while editing in the ad copy.
│
├─ Hyper-photorealistic (product photo, editorial portrait, lifestyle)
│    → gpt-image-2  (strongest prompt adherence + clean output)
│
├─ Creative / artistic / stylised (poster, illustration, conceptual art)
│    → nano-banana-3
│
├─ Image-to-image with reference (background swap, character consistency)
│    → nano-banana-3
│
├─ High-volume drafts / cost-sensitive
│    → nano-banana-3 --resolution 1K
│
└─ No preference / general use
     → nano-banana-3  (default)
```

## Model Differences (Caller Should Know)

| Capability | gpt-image-2 | nano-banana-3 |
|---|---|---|
| On-image text rendering | ✓ crisp at 24pt+ (headlines, CTAs, callout labels) | ✗ unreliable for small text. **Route any text-bearing request to gpt-image-2.** |
| Multiple variations (`n > 1`) | ✓ (one call, n results) | ✗ (one image per call; loop externally) |
| Explicit pixel sizes | ✓ (`size: "1024x1024"` etc.) | ✗ (aspect ratio + resolution tier 1K/2K/4K) |
| Image-to-image | fal `openai/gpt-image-2/edit` | fal `google/nano-banana-3/edit` |
| Output format | PNG | JPEG |
| Typical latency | 60-300s | 15-70s |
