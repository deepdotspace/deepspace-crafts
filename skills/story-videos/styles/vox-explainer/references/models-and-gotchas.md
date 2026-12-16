# Models & Gotchas

Everything here was learned the hard way while building this pipeline. Read it before
debugging — most failures are already solved below.

## Model selection (verify IDs live first)

All models run on fal through DeepSpace. Put a body such as `{"q": "<name>"}` in `body.json`
and list them with `deepspace integrations invoke fal/list-models --json -y -f body.json`, then
confirm one with `fal/get-model` and `{"model_id": "<id>"}` (it must report `runnable: true`; its
OpenAPI schema lists the input fields under `components.schemas.*Input`, and `pricing` gives the
unit price). Always pass bodies with `-f`, never inline user text in `-d '...'`.

| Job | Model | Price (fal, 2026-12) | Why |
|---|---|---|---|
| Keyframe / collage poster | `google/nano-banana-3` | ~$0.05 at 1K | best CN+EN text rendering; layered look |
| Animate — non-real content | `google/gemini-omni-flash/v1.2/image-to-video` | ~$0.085/s at 720p | keeps on-screen text stable, layered/parallax motion |
| Animate — **real people/brands** | `fal-ai/kling-video/o3/pro/image-to-video` | $0.14/s | the ONLY one that allows celebrities/logos |
| Element cut-out (advanced) | `fal-ai/birefnet/v2` | per compute second, ~$0.01 | `image_url` |
| Narration | `elevenlabs/tts/eleven-v4-turbo` | $0.04 / 1k chars | clean multilingual TTS; `voice`, `language_code` |
| Narration in a real voice | `fal-ai/minimax/voice-clone`, then `fal-ai/minimax/speech-02-hd` | $1.50 per clone (once), then $0.10 / 1k chars | clone returns `custom_voice_id`; TTS takes it as `voice_setting.voice_id` |
| Music | `fal-ai/minimax-music/v2.6` | $0.15 per track | `is_instrumental: true`; returns a long track, trim in mix |

### Content blocks (architecture-level, verified)
Feeding a recognizable **real celebrity + brand logos** into a video model:
- `gemini-omni-flash` (both image-to-video AND reference-to-video) → **blocked**:
  "The prompt is blocked due to prohibited contents". Removing the name from the prompt,
  converting PNG→JPG, or using a face-less silhouette does NOT help — it's the image content.
- `bytedance/seedance-2.0` → **blocked**: "Content suspected of infringing digital rights"
  (only an abstract silhouette passed).
- Kling O3 Pro (`fal-ai/kling-video/o3/pro/...`) → **allows it.** Use Kling for real people.
- The **local keyframe engine never hits this** (no video model in the loop) — the other way
  through for real-person content.

### Voice: always time from the actual audio
Narration is generated per beat, so each beat's length is the real spoken length. Always derive
final timing from the ACTUAL audio (ASR word timestamps via `asr_beats.py`), never from the script.

## API gotchas (DeepSpace + fal)

1. **Start a job, then poll.** `fal/run-model` returns a `jobId`; poll `fal/get-result` until
   `status` is `COMPLETED`. The result carries `output` (media URLs) and `costUsd`.
2. **`maxCostUsd` is a hold, not a price.** fal requires at least $2 for models priced per unit or
   per second; the run is charged the actual cost.
3. **fal answers 429 when busy.** `scripts/deepspace.py` retries the start with backoff and keeps
   polling; a poll is always safe to retry.
4. **Local files go in as `data:` URIs** (`deepspace.upload`), and request bodies are sent through
   stdin so large files never hit the shell's argument limit.
5. Field names are each model's own fal fields (`image_url`, `image_urls`, `aspect_ratio`,
   `duration` as a string for Seedance and Kling). Read them from `fal/get-model`.

## ffmpeg gotchas (this machine's build)

The local ffmpeg is minimal: **no libass, no drawtext** (no libfreetype). So:
- **Captions & watermark → render PNGs with Pillow and composite via `overlay`**
  (`scripts/text_overlay.py`). Size text by `min(W,H)` so it works in 16:9 and 9:16.
- **Off-aspect clips** (e.g. a 3:4 card in a 9:16 frame): use a blurred-cover background +
  fitted sharp foreground via `overlay`, not black bars.
- **Slow, don't freeze**: if a clip is shorter than its narration-driven segment, stretch it
  with `setpts` to fill instead of `tpad` freezing the last frame.
- **`blend` needs both inputs in the same pixel format** — convert both to `gbrp` before a
  `screen` blend (confetti overlay) or the whole frame turns magenta.
- **`sidechaincompress` output length follows its sidechain** — `apad` the narration track to
  the full duration, or `-shortest` will cut a music-only ending (e.g. a scrapbook outro).
- **Whip transitions**: `xfade` slides between shots; recompute each beat's start time
  (each transition overlaps by the transition duration) so narration/captions stay in sync.
- **Verify by extracting frames** — you can't read an mp4's content. `mjpeg` refuses
  full-range YUV, so add `format=yuvj420p` when grabbing jpgs.

## Host mode (Seedance reference-to-video + Omni, keyed)

- Seedance takes `image_urls` / `audio_urls`, `aspect_ratio`, a string `duration`, and a
  reference audio of 2-15 s. Omni takes `image_url` + `aspect_ratio` and is only verified to 10 s.
- Pricing units differ: Seedance is billed per 1k video tokens, Omni per second, nano-banana per
  image. Read `pricing` from `fal/get-model` before a big run.
- Full recipe and rules: `references/host-mode.md`.

## Cost

A ~30s standard film ≈ **$3** on fal (6 keyframes ~$0.33, 30 s of Omni at 720p ~$2.55, VO ~$0.02,
music $0.15). Measured 2026-12: a 5 s Omni clip at 720p cost $0.43, a 1K nano-banana-3 poster $0.05.
Narration in a cloned voice adds **$1.50 once** for the clone (saved in beats.json and reused) plus
$0.10 per 1k characters. A Host shot runs ~$0.33/s. The element-level advanced path adds ~15
background-removal calls (BiRefNet, billed per compute second).
