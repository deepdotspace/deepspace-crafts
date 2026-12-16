---
name: product-shots-image-gen
description: 'Unified image-generation engine for the product-shots ecosystem. Dispatches to the right model (Nano Banana 3 or gpt-image-2) with one parameterised script for text-to-image and image-to-image. All calls run through the DeepSpace CLI, so the only setup is a DeepSpace login (no provider keys). Auto-resizes oversized reference images to keep requests small. Use when the user says "generate an image", "make a picture", "create a visual", "render this", "edit this image", "做一张图", "生成图片", "改这张图" — or when invoked as the image-generation backend by another product-shots skill (main-image / detail-page / ad-creative / social-post / multi-angle). NOT a creative-direction skill: takes a prompt + optional reference images, returns a file path.'
license: MIT
metadata:
  author: motiful
  source: product-shots ecosystem
  skill_id: product_shots_image_gen
  version: "1.0"
---

# Image Gen

The **image-generation engine** of the product-shots ecosystem. A single, parameterised entry point: routes the request to the correct DeepSpace endpoint based on the model and whether reference images are passed, preprocesses reference images, and returns a saved file path.

**Backend: DeepSpace.** `scripts/generate.py` calls `deepspace integrations invoke` as a subprocess. Usage is billed to the user's DeepSpace account at the provider's cost, so no fal, OpenAI or Gemini keys are needed.

| Model | Text-only prompt | With `--reference-image` |
|---|---|---|
| `nano-banana-3` (default) | `gemini/generate-image` (`gemini-nano-banana-3`) | `fal/run-model` `google/nano-banana-3/edit` |
| `gpt-image-2` | `fal/run-model` `openai/gpt-image-2` | `fal/run-model` `openai/gpt-image-2/edit` |

## Before you start

Run `deepspace auth whoami`. If it fails, tell the user to run:

```bash
npm install -g deepspace
deepspace auth login
```

Usage is billed to their DeepSpace account at the provider's cost, so they need no fal, OpenAI or Gemini keys. Then install the one Python dependency once with `bash scripts/setup.sh` (Pillow).

Never ask the user to paste a key into chat; the DeepSpace login is the only credential.

## Engagement Principles

These rules always apply. Read them before acting.

1. **Auto-route — never ask the user.** The model name (`nano-banana-3` vs `gpt-image-2`) plus whether reference images are passed determines the endpoint and request shape. Caller specifies model; skill resolves the endpoint.
2. **Default to `nano-banana-3`** when the caller does not specify a model. It is the strongest all-round performer and supports both text-to-image and image-to-image. See `references/model-selection.md`.
3. **Reference images MUST be ≤1024px max dimension AND ≤1MB before being sent.** Auto-resize otherwise. Reason: references travel inline as base64 data URIs, and large ones slow or break the request. See `references/reference-image-handling.md`.
4. **Negative constraints are appended to the prompt as "Avoid: …", never sent as a separate parameter.** No supported model exposes a true `negative_prompt` field; this is by API design, not a workaround.
5. **Aspect ratio handling diverges by model.** `gpt-image-2`: translated to a pixel `size`. `nano-banana-3`: passed as a native aspect-ratio field. Caller passes `--aspect-ratio`; skill handles both.
6. **Output is always saved to disk and the path returned.** Never return base64 or URL to the caller — the file on disk is the canonical artifact. Default location uses a timestamp; caller can override with `--output`.
7. **Cost is logged on every call** (the `cost=$…` the DeepSpace call returns). Caller can budget. Observed: `nano-banana-3` text-only at 1K ≈ $0.04/image; 2K and edit calls cost more.
8. **Bounded retries on rate limits; fail-fast everywhere else.** A paid call retries up to **4 times** only when the platform refused it with HTTP 429 (15s, 30s, 60s, 90s backoff). A paid call that timed out may already be billed, so it is reported, never resubmitted; only the free `fal/get-result` poll also retries 503 / 504 / timeouts. Auth errors and content refusals fail fast — never retried. See `references/error-handling.md`.
9. **No provider keys.** The DeepSpace CLI login is the only credential; the script never reads or prints keys.

## Execution Procedure

Follow this procedure exactly. Each step maps to a section of `scripts/generate.py`.

```
generate_image(prompt, model, [aspect_ratio], [negative_prompt],
               [reference_images], [output_path]) → file_path

# Step 0 — DeepSpace CLI must be installed and logged in (see Before you start)

# Step 0a — Validate caller arguments + fill caller-context defaults
args = validate_args(args)                       # see references/parameter-spec.md
    # rejects empty prompt, unknown model, invalid aspect_ratio
    # auto-fills size for gpt-image-2 from aspect_ratio
args = lookup_caller_defaults(caller_skill, surface) | args
    # caller-skill-specific defaults from parameter-spec.md §Family-Specific Defaults
    # explicit args win over defaults (dict merge with args on the right)

# Step 1 — Resolve model
if not model:
    model = select_default_model(use_case)       # see references/model-selection.md
        # use_case from caller brief: "text-overlay" / "photorealistic" /
        # "creative" / "image-to-image" / "general" (default)
        # ⚠ "text-overlay" WINS over all others — any caller whose prompt
        # asks for on-image letters or digits (headlines, labels, CTAs,
        # price chips, callouts) MUST pass "text-overlay" so the dispatcher
        # routes to gpt-image-2. Nano Banana garbles small text.
    # supported: nano-banana-3 (default), gpt-image-2

# Step 2 — Preprocess reference images (if any)
for img_path in reference_images:
    img_path = maybe_resize(img_path, max_dim=1024, max_bytes=1MB)
    # Pillow thumbnail → temp file
    # passthrough if already within limits
    # see references/reference-image-handling.md

# Step 3 — Compose effective prompt and size
final_prompt = prompt + (" Avoid: " + negative_prompt if negative_prompt else "")
if model == "gpt-image-2":
    size = explicit --size OR OPENAI_SIZE_BY_RATIO[aspect_ratio] OR "1024x1024"

# Step 4 — Dispatch through DeepSpace (deepspace integrations invoke ... --json -y)
if model == "nano-banana-3":
    if reference_images:
        job = fal/run-model {model_id: "google/nano-banana-3/edit",
                             input: {prompt, image_urls: [data URIs], aspect_ratio, resolution}}
        poll fal/get-result {request_id: job.jobId} every 6s until COMPLETED (stop after 10 minutes; FAILED/ERROR/CANCELLED are final)
        images = output.images[*].url
    else:
        images = gemini/generate-image {prompt, model: "gemini-nano-banana-3",
                                        aspectRatio, imageSize: resolution}.base64Images
elif model == "gpt-image-2":
    if reference_images:
        job = fal/run-model {model_id: "openai/gpt-image-2/edit",
                             input: {prompt, image_urls: [data URIs], image_size: {width, height}}}
        poll fal/get-result as above
    else:
        job = fal/run-model {model_id: "openai/gpt-image-2",
                             input: {prompt, image_size: {width, height}, num_images: n}}
        poll fal/get-result as above

# Step 5 — On any non-ok result: retry only 429 refusals, otherwise exit with the error
                                                 # see references/error-handling.md

# Step 6 — Save + log
out_path = output_path OR ./output-<unix_ts>.<ext>
write_bytes(out_path, image_bytes)
log(model, elapsed, cost_usd, out_path)

# Self-check
assert out_path.exists()
assert out_path.stat().st_size > 10_000        # tiny files = broken response
return out_path
```

## TOC of Module Files

- `references/model-selection.md` — Model catalogue (image models supported by this skill), routing rules, decision tree for choosing the right model per use case (photorealism / text rendering / CJK text rendering).
- `references/parameter-spec.md` — Every CLI flag of `scripts/generate.py`: name, type, default, applicability per model, valid range. Single source of truth for what callers can pass.
- `references/reference-image-handling.md` — The 1024px / 1MB ceiling, multi-reference behaviour, passthrough rule, why we use Pillow `thumbnail` (preserves aspect ratio).
- `references/error-handling.md` — Common failure modes (not logged in / 429 / content refusal / malformed response) with diagnostic messages and recommended caller behaviour.

## Section Index

```
Goal                                              → SKILL.md intro paragraph
Engagement Principles                             → SKILL.md §Engagement Principles
Execution Procedure                               → SKILL.md §Execution Procedure
Model Selection                                   → references/model-selection.md
   Routing
   Model Catalogue
   Decision Tree
Parameter Spec                                    → references/parameter-spec.md
   CLI Flags
   Aspect Ratio → OpenAI Size Mapping
Reference Image Handling                          → references/reference-image-handling.md
   Auto-Resize Rule
   Multi-Reference Constraints
Error Handling                                    → references/error-handling.md
   Common Failure Modes
   Retry Patterns
```

## Tooling

- `scripts/generate.py` — the parameterised entry point. Stdlib + `Pillow` only, plus the `deepspace` CLI on PATH (it prints the install command if the CLI is missing).
- `scripts/setup.sh` — idempotent dependency installer (Pillow) that also checks the DeepSpace login. Run once before first use.
- **No** sub-skill calls. This skill is a leaf: it does not invoke other skills.
- Callers (other product-shots specialists) invoke via shell. Resolve the script path from the host's skill directory rather than hardcoding any platform path:
  ```
  # Path examples — pick whichever your harness uses; do NOT bake one in:
  #   Claude Code:  ~/.claude/skills/product-shots-image-gen/scripts/generate.py
  #   Codex:        ~/.agents/skills/product-shots-image-gen/scripts/generate.py
  #   Cursor:       ~/.cursor/skills/product-shots-image-gen/scripts/generate.py
  #   Windsurf:     ~/.codeium/windsurf/skills/product-shots-image-gen/scripts/generate.py
  #   Copilot:      ~/.copilot/skills/product-shots-image-gen/scripts/generate.py
  python <skill-dir>/scripts/generate.py \
      --prompt "..." --model nano-banana-3 --output ./out.jpeg
  ```
  or via direct Python import of the `generate_openai` / `generate_gemini` functions.

## Caller Contract

When invoked from another skill in the product-shots ecosystem (e.g., `product-shots-main-image` reaching its `image = generate_image(prompt)` step), the caller passes:

| Field | Required | Format | Skill behaviour |
|---|---|---|---|
| `prompt` | yes | string, ≤4000 chars | passed through (+ negative + aspect ratio appended) |
| `model` | no | `nano-banana-3` (default) or `gpt-image-2` | routed to the right DeepSpace endpoint |
| `aspect_ratio` | no | "1:1" / "16:9" / "9:16" / "4:3" / "3:4" / "3:2" / "2:3" / "4:5" / "5:4" / "21:9" | gpt-image-2: → `size`; Nano Banana 3: native field |
| `reference_images` | no | list of file paths | auto-resized to ≤1024px / ≤1MB before send |
| `negative_prompt` | no | string | appended as "Avoid: …" |
| `resolution` | no | "1K" / "2K" / "4K" | Nano Banana 3 only; default 2K, use 1K for drafts |
| `output` | no | file path | defaults to `./output-<ts>.<png\|jpeg>` |

Returns: file path on disk (PNG for gpt-image-2, JPEG for Nano Banana 3). Caller MUST treat the file as the canonical artifact.

## DeepSpace setup quickstart

```
# 1. Install and log in to DeepSpace (once)
npm install -g deepspace
deepspace auth login

# 2. Install dependencies
bash scripts/setup.sh

# 3. Test
python scripts/generate.py --prompt "a red apple on wood" \
                           --resolution 1K \
                           --output /tmp/test.jpeg
```
