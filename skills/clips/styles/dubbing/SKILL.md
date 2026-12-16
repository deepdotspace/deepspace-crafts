---
name: dubbing
description: Dub audio and video into other languages with ElevenLabs Dubbing, preserving the original speakers' voices. Use when translating videos, podcasts, or recordings into other languages, or localizing media content.
license: MIT
compatibility: Requires internet access, the DeepSpace CLI signed in (`npm install -g deepspace && deepspace auth login`), and ffmpeg for local files.
metadata: {"openclaw": {"requires": {"bins": ["deepspace"]}}}
---

# ElevenLabs Dubbing

Dub audio or video into other languages while preserving the original speakers' voices. ElevenLabs transcribes the source, translates it, re-voices each speaker in the target language with a clone of their own voice, and mixes the result back over the original background audio. It runs as the `fal-ai/elevenlabs/dubbing` model through DeepSpace, so no ElevenLabs API key is needed.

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

Dubbing is billed to the user's DeepSpace account at fal's price for ElevenLabs Dubbing, about $0.60 per minute of source media per target language, so they need no ElevenLabs or fal key.

## Workflow

1. **Get a URL** for the source media (a public `https://` URL, or a data URL for a small local file)
2. **Start** one dubbing run per target language with `fal/run-model`
3. **Poll** `fal/get-result` until `status` is `COMPLETED`, for at most 20 minutes
4. **Download** `output.video.url` (when you sent a video) or `output.audio.url` (when you sent audio)

## Quick Start (CLI)

```bash
# 1. Body for a video at a public URL, dubbed from English into Spanish
cat > dub.json <<'JSON'
{
  "model_id": "fal-ai/elevenlabs/dubbing",
  "input": {
    "video_url": "https://example.com/promo.mp4",
    "source_lang": "en",
    "target_lang": "es",
    "num_speakers": 1
  },
  "maxCostUsd": 2
}
JSON

# 2. Start the run
deepspace integrations invoke fal/run-model --json -y -f dub.json
# -> {"ok":true,"data":{"jobId":"<jobId>"}}

# 3. Poll every ~10 s until data.status is "COMPLETED" (a 30-second clip takes a few minutes).
#    Stop on FAILED, ERROR or CANCELLED, and give up after 20 minutes.
deepspace integrations invoke fal/get-result --json -y -d '{"request_id":"<jobId>"}'
# -> {"ok":true,"data":{"status":"COMPLETED","output":{"video":{"url":"https://...","content_type":"video/mp4"},"target_lang":"es"}}}

# 4. Download
curl -sL -o promo_es.mp4 "<data.output.video.url>"
```

If `fal/run-model` answers with a 429 (rate limit), wait 15-30 seconds and start it again; that refusal means no job was created. After a timeout or "fetch failed", don't resubmit: the first job may be running and would be billed twice. Report the error instead.

### Local files

The model needs a URL. For a small local file, send it inline as a data URL (a 1.5 MB, 30-second 540p clip works); build the body with a script so the base64 never passes through the shell:

```bash
node -e '
const fs = require("fs");
const [file, src, tgt] = process.argv.slice(1);
const mime = file.endsWith(".mp3") ? "audio/mpeg" : file.endsWith(".wav") ? "audio/wav" : "video/mp4";
const key = mime.startsWith("video") ? "video_url" : "audio_url";
const input = { [key]: `data:${mime};base64,${fs.readFileSync(file).toString("base64")}`, source_lang: src, target_lang: tgt };
fs.writeFileSync("dub.json", JSON.stringify({ model_id: "fal-ai/elevenlabs/dubbing", input, maxCostUsd: 2 }));
' promo.mp4 en es
deepspace integrations invoke fal/run-model --json -y -f dub.json
```

Shrink a large video first so it fits (the dub replaces the audio track anyway, and the output keeps the video you send):

```bash
ffmpeg -i promo.mp4 -vf "scale=-2:720" -c:v libx264 -crf 26 -c:a aac -b:a 128k promo_small.mp4
```

For longer media, host the file somewhere public (an app's storage, a bucket or a release asset) and pass its `https://` URL.

## Options

| Field | Required | Notes |
|-------|----------|-------|
| `video_url` | one of video/audio | Source video. Takes priority over `audio_url` when both are given; the output includes a dubbed video |
| `audio_url` | one of video/audio | Source audio; the output is dubbed audio only |
| `target_lang` | yes | ISO 639-1 code: `es`, `fr`, `de`, `ja`, `pt`, `zh`, `hi`, `it`, `ko` and others |
| `source_lang` | no | ISO 639-1 code. Omit to auto-detect |
| `num_speakers` | no | 1-50. Omit to auto-detect; set it when you know, since it improves voice separation |
| `highest_resolution` | no | Default `true`: dub at the highest resolution available |

The result has `output.video` when you sent a video, or `output.audio` when you sent audio, plus `output.target_lang`. Each file is `{url, content_type, file_name, file_size}`. To get the audio of a dubbed video, extract it: `ffmpeg -i promo_es.mp4 -vn -c:a copy promo_es.m4a`.

## Dubbing into Multiple Languages

Start one run per language; they process independently, so start them all, then poll each `jobId`:

```bash
for lang in es fr de ja; do
  node -e 'const b=require("./dub.json"); b.input.target_lang=process.argv[1]; console.log(JSON.stringify(b))' $lang > dub_$lang.json
  deepspace integrations invoke fal/run-model --json -y -f dub_$lang.json
done
```

Each language is billed for the full source length.

## Reviewing the Translation

The one-shot model does not expose its transcript or let you edit translations before voicing. When the user needs to approve or correct the translated script (brand names, legal wording, tone), build the dub in steps instead:

1. **Transcribe with timings** with ElevenLabs Scribe v2 on fal (about $0.008 per minute). Extract the audio (`ffmpeg -i in.mp4 -vn -ac 1 -ar 16000 -b:a 48k in.mp3`), send it as `audio_url` (a data URL works, built the same way as under Local files), and poll as above:
   ```json
   {"model_id": "fal-ai/elevenlabs/speech-to-text/scribe-v2", "input": {"audio_url": "data:audio/mpeg;base64,...", "language_code": "eng", "diarize": true, "tag_audio_events": false}, "maxCostUsd": 2}
   ```
   `data.output.words` lists each word with `start`, `end` (seconds) and `speaker_id`. Group consecutive words into segments, breaking at sentence-ending punctuation or a pause over about 0.6 seconds, and keep each segment's first `start` and last `end`.
2. **Translate** the segments yourself, keeping each one about as long as the original when spoken. Show the user the side-by-side script and apply their edits.
3. **Voice each segment** with `elevenlabs/generate-speech-with-timestamps` (see the text-to-speech skill), using `eleven_v4` or `eleven_multilingual_v2` and a voice close to the speaker's. This uses a stock voice, not a clone of the speaker.
4. **Place and mix** with ffmpeg: delay each clip to its segment's `start` (`adelay`), mix them (`amix`), and if a clip runs longer than its slot speed it up slightly with `atempo` (up to about 1.15).
5. **Mux** the new track over the video: `ffmpeg -i in.mp4 -i dub.mp3 -map 0:v -map 1:a -c:v copy -shortest out.mp4`.

## States

`fal/get-result` reports `data.status`:

| Status | Meaning |
|--------|---------|
| `IN_QUEUE` | Waiting for a worker |
| `IN_PROGRESS` | Transcribing, translating and voicing |
| `COMPLETED` | Finished; `data.output` holds the file URLs |
| `FAILED`, `ERROR`, `CANCELLED` | Final: stop polling. The error says why (often an unreachable or undecodable source) |

If a job is still not `COMPLETED` after 20 minutes, stop polling and tell the user, with the `jobId` so it can be checked later.

## Not available through DeepSpace

ElevenLabs' Dubbing Projects API (`/v1/dubbing/project`) needs a direct ElevenLabs account and is not passed through DeepSpace. That covers project-level source transcript review and segment editing, per-segment translation edits and regeneration, `keyterms`, `cloning_strength` and other voice settings, and downloading the lossless WAV. The step-by-step path under Reviewing the Translation covers the most common reason to use them. The [API reference](references/api-reference.md) and [installation guide](references/installation.md) describe that direct API.

## Error Handling

- **Not signed in**: run `deepspace auth login`
- **`insufficient_credits`**: the account needs credits to cover the `maxCostUsd` hold
- **`max_cost_too_low`**: `maxCostUsd` is a hold, not the charge; it must be at least $2, and at least $0.60 per source minute for longer media. The run is charged its actual cost
- **429 from fal**: rate limited; wait 15-30 seconds and start the run again
- **`FAILED` with a fetch or decode error**: the URL is not public, or the file is not a common audio or video format
- **Expired download URL**: download the result soon after it completes

## References

- [API Reference](references/api-reference.md) (direct ElevenLabs Dubbing Projects API only)
- [Installation Guide](references/installation.md) (direct ElevenLabs API only)
