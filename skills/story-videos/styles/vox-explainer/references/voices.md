# Voice roster — ElevenLabs (pick a `voice` per film)

Set `voice.voice` in beats.json. Narration runs on `elevenlabs/tts/eleven-v4-turbo` (fal, through
DeepSpace), which speaks any language: set `voice.language` (an ISO code such as `en`, `zh`, `ja`)
to the film's language. **Match gender and tone to the topic** — don't just leave the default.

Skill default: **`Brian`** (male, deep, documentary). Override per film.

## Premade voices (any language)
| voice | character | gender |
|---|---|---|
| `Brian` | deep, resonant, comforting — default | M |
| `Daniel` | steady broadcaster | M |
| `George` | warm, captivating storyteller | M |
| `Bill` | wise, mature, balanced | M |
| `Charlie` | deep, confident, energetic | M |
| `Liam` | energetic social-media creator | M |
| `Eric` | smooth, trustworthy | M |
| `Chris` | charming, down-to-earth | M |
| `Roger` | laid-back, casual, resonant | M |
| `Adam` | dominant, firm | M |
| `River` | relaxed, neutral, informative | N |
| `Alice` | clear, engaging educator | F |
| `Matilda` | knowledgeable, professional | F |
| `Sarah` | mature, reassuring, confident | F |
| `Bella` | professional, bright, warm | F |
| `Jessica` | playful, bright, warm | F |
| `Laura` | enthusiastic, quirky | F |
| `Lily` | velvety actress | F |

The full library (over a thousand community voices, with IDs, labels and preview URLs):
`echo '{}' | deepspace integrations invoke elevenlabs/list-voices --json -y -f -` (about $0.001).
A voice ID from that list also works as `voice.voice`.

## How to pick (per scenario)
1. **Language** — set `voice.language` to the film's language; every voice above speaks it.
2. **Gender + energy to the topic** — documentary/authoritative → `Brian`/`Daniel`/`George`;
   explainer/educational → `Alice`/`Matilda`/`River`; upbeat social ad → `Liam`/`Jessica`.
3. Keep ONE voice for the whole film (consistency). Set it once in `voice.voice`.

Example: `"voice": {"voice": "Alice", "language": "en"}`.

## Voice cloning

To narrate in a real person's own voice, set `"voice": {"clone_ref": "path/to/sample.mp3",
"language": "en"}`. The sample is cloned once with `fal-ai/minimax/voice-clone` (**$1.50**; the id is
saved as `voice.clone_voice_id` and reused on re-runs), then every beat is voiced with
`fal-ai/minimax/speech-02-hd` in that voice ($0.10 per 1k characters). A clean 20–60s solo-voice
sample works best (10 s minimum).
