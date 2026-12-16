# Recommended API Providers (On-Demand & Mode-Routed)

This guide supplements [selected-provider execution](autopilot.md#selected-provider-execution) and the [unified A workflow](mode-execution-boundaries.md#a-unified-workflow). Always respect the Skill's resolution priority first: **explicit user choice → selected style contract → available configured route**.

Every paid route below runs through **DeepSpace**, so the user needs one DeepSpace login and no provider API keys. Usage is billed to their DeepSpace account at the provider's cost. If `deepspace auth whoami` fails, ask the user to run `npm install -g deepspace` and `deepspace auth login`.

## Light-Touch Proactive & Style-Filtered Guidance

- **Zero interruption when unnecessary**:
  - Do **NOT** interrupt users who already have a working built-in image/video tool (such as Codex's native image generator or an authorized Google Flow browser session for A-mode).
  - **Never** suggest paid image APIs for pure-code styles (**B3**, **B7**, **B9**, **B10**).
- **A-mode guidance at Prompt Package Handoff (`A1–A10`)**: when delivering confirmed A-mode prompts, naturally add 1–2 sentences noting that the user can generate directly in **Google Flow** (or let you run a small preview test there), and that without Flow you can generate the clips through DeepSpace (Seedance on fal, below).
- **B-mode guidance at Configuration Check (`B1, B2, B4, B5, B6, B8`)**: when the host has **no built-in reference-image generator** (e.g., Claude Code, OpenCode, Cursor, terminal), use the bundled [`scripts/deepspace-image.mjs`](../scripts/deepspace-image.mjs) adapter.

### Route Map

| Scenario / Creation Mode | Route | Models |
| --- | --- | --- |
| **B · Code Engine (`B1, B2, B4, B5, B6, B8` still art & cutouts when no built-in image tool exists)** | [`scripts/deepspace-image.mjs`](../scripts/deepspace-image.mjs) | Prioritize **`gpt-image-2`** (default: `openai/gpt-image-2/edit` with `--reference`, up to 15 references, strongest `--reference` style/character lock in the author's benchmarks; `openai/gpt-image-2` for text-only prompts); optional `fal-ai/nano-banana-2/edit` (about $0.08/img, up to 14 references), `fal-ai/nano-banana-pro/edit` and `google/nano-banana-3` |
| **B · Code Engine (`B3, B7, B9, B10` pure-code styles)** | **None (`0` API calls)** | 100% local procedural CRT / pixel / vector stroke / slice-of-life rendering |
| **B · narration** | [`scripts/gemini-media.mjs`](../scripts/gemini-media.mjs) speech, or ElevenLabs through DeepSpace (B4 Brian, see [B4 audio](b4-audio-direction.md)) | `google/gemini-3.8-flash-tts` on fal with Google prebuilt voices; ElevenLabs voices by ID. Free `edge-tts` ([`scripts/edge-tts-narrate.mjs`](../scripts/edge-tts-narrate.mjs)) needs no account |
| **A · Model Engine (`A1–A10`) without Google Flow** | `deepspace integrations invoke fal/run-model` | `bytedance/seedance-2.0/mini/text-to-video` for text-led styles; `bytedance/seedance-2.0/mini/reference-to-video` for reference-locked styles (`A4`, `A6`, `A7`, or custom 3-view sheets). Both take `480p`/`720p` and 4–15 s; about $0.6 for a 4 s 720p clip |

---

## 1. B · Code Engine still art — `scripts/deepspace-image.mjs`

- Submits local bundled `--reference` sheets inline (as data URIs) to the fal model through DeepSpace, polls the result, and runs the corner-referenced `--cutout` floodfill that strips `#FFFFFF` / warm-cream backgrounds while keeping enclosed pure-white stickman heads and ball hands opaque.
- `--lock-before before.png --lock-region x,y,w,h` keeps outside-region pixels identical to the `before` frame (also available as [`scripts/b4-lock-region.mjs`](../scripts/b4-lock-region.mjs)).
- `--model` takes `gpt-image-2` (default), `nano-banana-2-edit`, `nano-banana-3`, `nano-banana-pro-edit`, or any runnable fal image endpoint id (check it first with `echo '{"model_id":"<endpoint>"}' | deepspace integrations invoke fal/get-model --json -y -f -`).

### Style-by-Style Reference Routing (`B1–B10`)

| Style | Needs Image API? | Flags (`scripts/deepspace-image.mjs`) | Mandatory Bundled `--reference` Anchor |
| --- | --- | --- | --- |
| **B1 · Minimal Line Art** | Yes (character/prop cels) | `--size 1K --cutout` | `assets/b1/character-acting-reference.png`, `assets/b1/approved-2026-10-23-motion-sheet.png` |
| **B2 · Colorful Hand-Drawn** | Yes (empty `16:9` room/table plates; stickman animated in code!) | `--aspect 16:9 --size 1K`, zero characters in plate PNG! | `assets/b2/approved-style-board.jpg` |
| **B3 · Retro TV** | **No (`0` API calls)** | 100% declarative/procedural CRT code (`scripts/b3_crt_engine.py`) | Compare against portable B3 showcase films |
| **B4 · Survival Thriller** | Yes (dark-comic state pairs + `--lock-before`) | `--size 1K` + `--lock-before`/`scripts/b4-lock-region.mjs` | `assets/b4/reference-01-motor-room.png`, `assets/b4/reference-03-driver.png` + `style-lock.txt` |
| **B5 · Avatar Explainer** | Yes (custom presenter head) | `--size 1K --cutout` | `assets/b5/reference/0000.png` |
| **B6 · Dynamic Meme** | Yes (`2K` stages + puppets) | `--size 2K` stages, `--size 1K --cutout` closed coats/heads | `assets/b6/reference/approved-character-v21b.png` (`see b6-b8-cross-platform-production.md`) |
| **B7 · Pixel Theater** | **No (`0` API calls)** | 100% native `320×180 -> 6×` integer pixel code (`scripts/b7_pure_pixel_kit.py`) | Bundled B7 pixel helpers & showcases |
| **B8 · Greek Mythology** | Yes (`2K` cel worlds + stickmen) | `--size 2K` stages, `--size 1K --cutout` pure stickmen | **Exclusively** `assets/b8/olympian-pantheon-v1/` or `assets/b8/approved-midas-r3-v1/` (never non-stickman stills!) |
| **B9 · Whiteboard Sketch** | **No (`0` API calls)** | 100% editable vector stroke-queue code (`scripts/b9_sketch_kit.py` + `scripts/b9_check_stroke_schedule.py`) | `assets/b9/reference-index.json` |
| **B10 · Slice of Life** | **No (`0` API calls)** | 100% local layered Python `Painter` + procedural 3-layer soundscape | `assets/b10/reference-index.json` |

### Execution Boundaries

1. **Disclose scope & obtain cost authorization before `--allow-network`**: state the planned image count, model, resolution (`1K` / `2K`) and estimated cost before running billable calls.
2. `scripts/deepspace-image.mjs` requires explicit `--allow-network`, writes `<output>.request.json` (recording the fal `request_id`), polls for at most 5 minutes and performs **one submission**, resubmitting only when DeepSpace clearly refuses it for rate limiting. If a call fails or times out, inspect the receipt and request id before retrying; never resubmit blindly.
   ```bash
   node scripts/deepspace-image.mjs \
     --aspect 1:1 \
     --size 1K \
     --cutout \
     --reference assets/b8/olympian-pantheon-v1/hades-turnaround-3view.jpg \
     --prompt-file /absolute/project/prompts/hero.txt \
     --output /absolute/project/assets/hero.png \
     --allow-network
   ```
3. **Compress large PNG references when chaining**: If passing a newly generated multi-megabyte `2K` PNG back as `--reference`, save a crisp `1024px–1152px` `.jpg` reference copy inside the project folder so payloads stay lightweight and fast.

---

## 2. A · Model Engine (`A1–A10`) without Google Flow — Seedance through DeepSpace

By default, **A · Model Engine** targets **Google Flow** (operated by the user from the delivered standalone prompt package, or via the Agent's built-in browser within authorized credit limits; see [getting-started](getting-started.md)). When the user does **not** have Google Flow access or wants pay-as-you-go generation, run Seedance on fal through DeepSpace:

Write the request body to a file. Never paste shot text inside a single-quoted `-d '...'`: an apostrophe breaks the quoting, and large data-URI references exceed the command-line limit.

```bash
cat > body.json <<'JSON'
{"model_id":"bytedance/seedance-2.0/mini/text-to-video",
 "input":{"prompt":"<shot prompt>","duration":"4","resolution":"720p","aspect_ratio":"16:9","generate_audio":true},
 "maxCostUsd":2}
JSON
deepspace integrations invoke fal/run-model --json -y -f body.json
# -> {"ok":true,"data":{"jobId":"..."}}
echo '{"request_id":"<jobId>"}' | deepspace integrations invoke fal/get-result --json -y -f -
# Poll every ~6 s for up to 20 minutes until data.status is COMPLETED; FAILED, ERROR and CANCELLED are final.
# The clip is at data.output.video.url. Resubmit only when run-model was refused for rate limiting, never after a timeout.
```

For reference-locked styles use `bytedance/seedance-2.0/mini/reference-to-video` and put the character/style sheets in the body file as `image_urls` (data URIs work; build the file with a script rather than pasting base64). Use `480p` for representative tests and `720p` after acceptance; confirm current fields and prices with `fal/get-model` before a billable run.

**Execution Boundary**: Never silently substitute an API when the user requested showcase-matched Google Flow browser generation; present this as an explicit pay-as-you-go option, inspect live model parameters, and obtain cost authorization before any billable call under [selected-provider execution](autopilot.md#selected-provider-execution) and the [unified A workflow](mode-execution-boundaries.md#a-unified-workflow).
