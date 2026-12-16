---
name: text-to-speech
description: Convert text to speech using ElevenLabs voice AI. Use when generating audio from text, creating voiceovers, building voice apps, or synthesizing speech in 90+ languages.
license: MIT
compatibility: Requires internet access and the DeepSpace CLI, signed in (`npm install -g deepspace && deepspace auth login`).
metadata: {"openclaw": {"requires": {"bins": ["deepspace"]}}}
---

# ElevenLabs Text-to-Speech

Generate natural speech from text - supports 90+ languages, multiple models for quality vs latency tradeoffs. Examples default to `eleven_v4`, the latest and highest-quality model. Calls run through DeepSpace, so no ElevenLabs API key is needed.

## Before you start

Check that the DeepSpace CLI is installed and signed in:

```bash
deepspace auth whoami
```

If that fails, ask the user to run:

```bash
npm install -g deepspace
deepspace auth login
```

Speech is billed to the user's DeepSpace account at ElevenLabs' per-character price, so they need no ElevenLabs key. If the speech is for a website or web app, it can be published with `npm create deepspace` and `deepspace deploy`.

## Quick Start

### CLI

```bash
# Write the body to a file (the text is a JSON string: escape " and newlines)
cat > tts-body.json <<'JSON'
{"text": "Hello, welcome to ElevenLabs! Let's get started.", "voice_id": "6WwXjDDEMyNmFG95zycZ", "model_id": "eleven_v4"}
JSON

deepspace integrations invoke elevenlabs/generate-speech --json -y -f tts-body.json > tts.json
# -> {"ok":true,"data":{"audioUrl":"data:audio/mpeg;base64,...","voice_id":"...","model_id":"eleven_v4","output_format":"mp3_44100_128"}}

# The audio comes back as a data URL; decode it to a file
node -e 'const r=require("./tts.json");require("fs").writeFileSync("output.mp3",Buffer.from(r.data.audioUrl.split(",")[1],"base64"))'
```

Always pass the body as a file with `-f`, never as user text inside a single-quoted `-d '...'`: a word like "can't" breaks the shell quoting. Writing the file with your file tool works too.

### In a DeepSpace app (JavaScript)

```javascript
import { integration } from "deepspace";

const result = await integration.post("elevenlabs/generate-speech", {
  text: "Hello, welcome to ElevenLabs!",
  voice_id: "6WwXjDDEMyNmFG95zycZ", // Eldrin
  model_id: "eleven_v4",
});
if (!result.success) throw new Error(result.error);
new Audio(result.data.audioUrl).play(); // a data URL plays directly
```

`integration.post` works in React components, event handlers and server code of an app made with `npm create deepspace`.

### With word timings

`elevenlabs/generate-speech-with-timestamps` takes the same body and also returns `alignment` (`characters`, `character_start_times_seconds`, `character_end_times_seconds`), for captions, karaoke highlighting or lining speech up with video.

## Models

| Model ID | Languages | Latency | Best For |
|----------|-----------|---------|----------|
| `eleven_v4` | 90+ | Standard | **Default in these examples.** Highest quality, emotional range, audio tags |
| `eleven_v4_turbo` | 90+ | ~100ms | DeepSpace's default when `model_id` is omitted. Near-v4 quality at half the price |
| `eleven_flash_v2_5` | 32 | ~75ms | Lowest latency, lowest cost |
| `eleven_flash_v2` | English | ~75ms | English-only, lowest latency |
| `eleven_multilingual_v2` | 29 | Standard | Previous generation; most stable on very long-form generations |
| `eleven_v3` | 70+ | Standard | Previous generation expressive model |

`eleven_turbo_v2_5` and `eleven_turbo_v2` are superseded by the Flash models (same output, lower latency) — use `eleven_flash_v2_5` / `eleven_flash_v2` instead.

**Price:** `eleven_v4_turbo` and the Flash models bill at the base rate ($0.052 per 1,000 characters on a paid DeepSpace plan, $0.16 on the free plan); `eleven_v4`, `eleven_multilingual_v2` and `eleven_v3` bill at twice that. One request takes up to 5,000 characters.

**Eleven v4 notes:** supports only `stability` and `similarity_boost` voice settings (no `style`), does not support SSML. Direct delivery with audio tags such as `[whispers]`, `[laughs]`, `[sarcastic]`.

## Voice IDs

**Voices to start with:**
- `6WwXjDDEMyNmFG95zycZ` - Eldrin (male, crisp British baritone; DeepSpace's default)
- `OZ0L6eISlOejga3XjDFt` - Talia (female, warm, soft)

ElevenLabs retires its older default voices (George `JBFqnCBsd6RMkjVDRZzb`, Sarah `EXAVITQu4vr4xnSDxMaL` and the rest of that set) on 2026-12-31. Until then they still work, but the response carries a `warning` naming the suggested replacement; switch to it. Do not use a voice ID from memory. To choose another voice, list them:

```bash
deepspace integrations invoke elevenlabs/list-voices --json -y -d '{}' > voices.json
node -e 'for (const v of require("./voices.json").data.voices) console.log(v.voice_id, v.name, v.category, v.gender, v.accent, v.use_case)'
```

The list includes the shared Voice Library (well over a thousand `professional` voices), each with a `preview_url` to listen to first.

## Voice Settings

Fine-tune how the voice sounds:

- **Stability**: How consistent the voice stays. Lower values = more emotional range and variation, but can sound unstable. Higher = steady, predictable delivery.
- **Similarity boost**: How closely to match the original voice sample. Higher values sound more like the original but may amplify audio artifacts.
- **Style**: Exaggerates the voice's unique style characteristics (v2/v3 models; not supported on Eleven v4).
- **Speaker boost**: Post-processing that enhances clarity and voice similarity.

```bash
deepspace integrations invoke elevenlabs/generate-speech --json -y -f - <<'JSON'
{
  "text": "Customize my voice settings.",
  "voice_id": "6WwXjDDEMyNmFG95zycZ",
  "model_id": "eleven_v4",
  "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}
}
JSON
```

See [references/voice-settings.md](references/voice-settings.md) for presets. Its Python and JavaScript examples use the ElevenLabs SDK directly; through DeepSpace, pass the same values in `voice_settings` (`speed` is not available).

## Output Formats

Set `output_format` (default `mp3_44100_128`):

| Format | Description |
|--------|-------------|
| `mp3_44100_128` | MP3 44.1kHz 128kbps (default) - compressed, good for web/apps |
| `mp3_44100_192` | MP3 44.1kHz 192kbps - higher quality compressed |
| `mp3_44100_96`, `mp3_44100_64` | MP3 44.1kHz, smaller files |
| `mp3_22050_32` | MP3 22.05kHz 32kbps - smallest MP3 files |
| `pcm_16000`, `pcm_22050`, `pcm_24000`, `pcm_44100` | Raw PCM - use for real-time processing |
| `opus_48000_32` to `opus_48000_192` | Opus 48kHz - efficient streaming codec |

## Not available through DeepSpace

These upstream features need a direct ElevenLabs account and are not passed through DeepSpace's speech endpoints: `language_code`, `apply_text_normalization`, `audio_effects` (filters, reverb, background noise, pan), request stitching (`previous_text`, `next_text`, `previous_request_ids`), the `speed` setting, streaming and WebSocket output (the audio arrives as one file), the `ulaw_8000`, `alaw_8000` and `wav_44100` formats, and voice cloning or design. To pin pronunciation of numbers or dates, write them out in words. The [streaming](references/streaming.md) and [installation](references/installation.md) references describe the direct ElevenLabs API.

## Error Handling

The CLI prints one JSON line. On failure `ok` is `false` and `error` says why:

- **Not signed in**: run `deepspace auth login`
- **`insufficient_credits`**: the DeepSpace account needs credits
- **400 / validation error**: check `voice_id`, `model_id`, `output_format` and that `text` is at most 5,000 characters
- **429**: rate limited; wait a few seconds and retry. Retry only on a clear refusal like this; after a timeout or "fetch failed", check before resending, since the first request may have been billed

## Tracking Costs

DeepSpace bills per character of `text` at the model's rate (see Models). Split long scripts into requests of up to 5,000 characters at sentence boundaries and join the files with ffmpeg.

## References

- [Voice Settings](references/voice-settings.md)
- [Streaming Audio](references/streaming.md) (direct ElevenLabs API only)
- [Installation Guide](references/installation.md) (direct ElevenLabs API only)
