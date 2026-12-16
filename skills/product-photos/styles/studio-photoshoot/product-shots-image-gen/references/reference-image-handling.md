---
name: reference-image-handling
description: Auto-resize policy for reference images — caps every reference at ≤1024px max dimension and ≤1MB file size, because references travel inline as base64 data URIs and large ones slow or break the request. Uses PIL thumbnail to preserve aspect ratio. Documents passthrough rule, multi-reference constraints, and what this preprocessing intentionally does not do (no smart crop, no background removal, no upscale). Loaded by the parent SKILL.md's Execution Procedure Step 2.
---

# Reference Image Handling

How `--reference-image` paths are preprocessed before sending.

## Execution Procedure

```
maybe_resize(path: Path, max_dim: int = 1024, max_bytes: int = 1024*1024) → Path

if path.stat().st_size ≤ max_bytes:
    with PIL.Image.open(path) as im:
        if max(im.size) ≤ max_dim:
            return path                          # passthrough — no temp file

with PIL.Image.open(path) as im:
    im.thumbnail((max_dim, max_dim), Image.LANCZOS)
    suffix = ".jpg" if im.mode == "RGB" else path.suffix
    tmp = Path(tempfile.mktemp(prefix="ref_", suffix=suffix))
    if suffix == ".jpg":
        im.convert("RGB").save(tmp, "JPEG", quality=88, optimize=True)
    else:
        im.save(tmp, optimize=True)

log "auto-resized {path.name}: {orig_kb}KB → {new_kb}KB ({max_dim}px max)"
return tmp
```

## Why This File Exists

Reference images are sent to fal's edit models as base64 data URIs inside the request body. Base64 inflates the payload by ~33%, so a camera-original 5-10MB photo becomes a very large request that is slow to upload and can time out before the model starts. Downsizing to 1024px loses nothing the edit models use: they work at that scale internally.

All image-to-image callers in this collection (`product-shots-ad-creative`, `product-shots-detail-page`, `product-shots-multi-angle`, `product-shots-main-image`) inherit this safeguard automatically.

## Auto-Resize Rule (Plain English)

For every path passed via `--reference-image`:

```
if file_size ≤ 1 MB AND max_dimension ≤ 1024 px:
    passthrough — use the file as-is
else:
    resize with PIL.Image.thumbnail((1024, 1024), LANCZOS)
    save to a temp file (.jpg if RGB, original ext otherwise)
    log: "auto-resized X.png: 2520KB → 980KB (1024px max)"
    use the temp file
```

`thumbnail()` preserves aspect ratio — it scales so the longer side equals 1024 and the shorter side is computed proportionally. RGB images are saved as JPEG (quality=88) for smaller payload; non-RGB (e.g., RGBA with alpha) keep the original format.

## Multi-Reference Constraints

| Model | Max references per call | Notes |
|---|---|---|
| nano-banana-3 | 9 (practical limit) | Each becomes one entry in `image_urls` for `google/nano-banana-3/edit` |
| gpt-image-2 | 16 | Each becomes one entry in `image_urls` for `openai/gpt-image-2/edit`; cost scales with input tokens |

For callers needing >9 references (rare; usually for character-consistency master sheets), batch into multiple calls and feed the most-recent outputs as references to subsequent calls.

## What This Skill Does NOT Do

- **Crop intelligently** — `thumbnail` is a uniform scale-down, not subject-aware cropping. If the caller needs a specific crop (e.g., face-centered), the caller is responsible for pre-cropping before passing the path.
- **Background remove** — out of scope; use a separate tool.
- **Upscale** — only ever downsamples. If the source is already small, it passes through untouched.
- **Persist resized files** — temp files are created in `tempfile.mktemp()` and not cleaned. OS cleanup handles them. Don't rely on temp paths surviving across calls.
