---
name: sound-effects
description: Generate sound effects from text descriptions using ElevenLabs. Use when creating sound effects, generating audio textures, producing ambient sounds, cinematic impacts, UI sounds, or any audio that isn't speech. Supports looping, duration control, and prompt influence tuning.
license: MIT
compatibility: Requires internet access and the DeepSpace CLI signed in (`npm install -g deepspace && deepspace auth login`).
metadata: {"openclaw": {"requires": {"bins": ["deepspace"]}}}
---

# ElevenLabs Sound Effects

Generate sound effects from text descriptions — supports looping, custom duration, and prompt adherence control. ElevenLabs' sound effect models run on fal through DeepSpace (`fal/run-model`), so no ElevenLabs API key is needed.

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

Sound effects are billed to the user's DeepSpace account at fal's price for the ElevenLabs model (about $0.002 per second of audio when checked in December 2026), so they need no ElevenLabs or fal key.

## Quick Start (CLI)

```bash
# 1. Write the body to a file, so quotes and apostrophes in the description stay intact
cat > sfx.json <<'JSON'
{
  "model_id": "elevenlabs/sound-effects/v3",
  "input": {"text": "Thunder rumbling in the distance with light rain"},
  "maxCostUsd": 2
}
JSON

# 2. Start the run
deepspace integrations invoke fal/run-model --json -y -f sfx.json
# -> {"ok":true,"data":{"jobId":"<jobId>"}}

# 3. Poll every ~5 s until data.status is "COMPLETED" (usually seconds). Stop on FAILED, ERROR or CANCELLED,
#    and give up after 5 minutes, reporting the jobId instead of starting a new run.
deepspace integrations invoke fal/get-result --json -y -f - <<'JSON'
{"request_id": "<jobId>"}
JSON
# -> {"ok":true,"data":{"status":"COMPLETED","output":{"audio":{"url":"https://...","content_type":"audio/mpeg"}}}}

# 4. Download
curl -sL -o thunder.mp3 "<data.output.audio.url>"
```

`maxCostUsd` is a hold, not the charge: the run is charged its actual cost. These models are priced per second, so the hold must be at least $2.

If `fal/run-model` answers with a 429 (rate limit), wait 15-30 seconds and start it again; that refusal means no job was created. After a timeout or "fetch failed", don't resubmit: the first job may be running and would be billed twice. Check the saved `jobId` instead.

## Parameters

Put these in `input`. The model is chosen with `model_id` in the body:

| `model_id` | ElevenLabs model | Notes |
|------------|------------------|-------|
| `elevenlabs/sound-effects/v3` | `eleven_text_to_sound_v3` (SFX v3) | Use this one: it follows multi-part prompts more closely, handles music and vocals better, and sounds more natural. Duration up to 30 s |
| `fal-ai/elevenlabs/sound-effects/v2` | `eleven_text_to_sound_v2` | The older model. Duration up to 22 s |

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `text` | string (required) | — | Description of the desired sound effect |
| `duration_seconds` | number \| null | null (auto) | Duration 0.5–30s (0.5–22s on v2); auto-calculated if null |
| `prompt_influence` | number | 0.3 | How closely to follow the prompt (0–1) |
| `loop` | boolean | false | Generate a seamlessly looping sound |
| `output_format` | string | `mp3_44100_128` | See Output Formats |

## Examples with Parameters

```json
{"model_id": "elevenlabs/sound-effects/v3",
 "input": {"text": "Gentle forest ambiance with birds chirping", "duration_seconds": 10.0, "prompt_influence": 0.5, "loop": true},
 "maxCostUsd": 2}
```

```json
{"model_id": "elevenlabs/sound-effects/v3",
 "input": {"text": "Soft notification chime", "duration_seconds": 1.0, "prompt_influence": 0.8},
 "maxCostUsd": 2}
```

The first is a looping 10-second ambient sound; the second is a short UI sound with high prompt adherence. Send each the same way as the Quick Start.

## Output Formats

Set `output_format` in `input`:

| Format | Description |
|--------|-------------|
| `mp3_44100_128` | MP3 44.1kHz 128kbps (default) |
| `pcm_44100` | Raw uncompressed CD quality |
| `opus_48000_128` | Opus 48kHz 128kbps — efficient compressed |
| `ulaw_8000` | μ-law 8kHz — telephony |

Full list: `mp3_22050_32`, `mp3_44100_32`, `mp3_44100_64`, `mp3_44100_96`, `mp3_44100_128`, `mp3_44100_192`, `pcm_8000`, `pcm_16000`, `pcm_22050`, `pcm_24000`, `pcm_44100`, `pcm_48000`, `ulaw_8000`, `alaw_8000`, `opus_48000_32`, `opus_48000_64`, `opus_48000_96`, `opus_48000_128`, `opus_48000_192`. The file is at `data.output.audio.url` whatever the format.

## Prompt Tips

- Be specific: "Heavy rain on a tin roof" > "Rain"
- Combine elements: "Footsteps on gravel with distant traffic"
- Specify style: "Cinematic braam, horror" or "8-bit retro jump sound"
- Mention mood/context: "Eerie wind howling through an abandoned building"

## Error Handling

- **Not signed in**: run `deepspace auth login`
- **`insufficient_credits`**: the account needs credits to cover the `maxCostUsd` hold
- **`max_cost_too_low`**: raise `maxCostUsd` to at least $2
- **422**: Invalid parameters (check duration range, prompt_influence range)
- **429**: Rate limit exceeded; wait 15-30 seconds and start the run again
- **`FAILED`**: final; the error says why. Fix the input before starting a new run

## References

- [Installation Guide](references/installation.md) (direct ElevenLabs API only)
