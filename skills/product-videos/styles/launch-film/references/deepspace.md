# DeepSpace: one account for every paid service

Pictures, moving shots, a voice, real-world sound effects and a song all run through the DeepSpace CLI. The person needs no fal, ElevenLabs, Higgsfield or Suno account: usage is billed to their DeepSpace account at the provider's cost. The cost rule in SKILL.md still holds for every call: read the price, say it, wait for a yes.

## Check it is there

```bash
deepspace auth whoami
```
If that fails, the person runs `npm install -g deepspace` and then `deepspace auth login` (they sign in themselves). Without it, use the other ways in `services.md`.

## Read the model and its price first

Models change in weeks, so read them live (`video-models.md`, Rule 1):
```bash
deepspace integrations invoke fal/list-models --json -y -d '{"q":"seedance","limit":20}'   # what exists today
deepspace integrations invoke fal/get-model --json -y -d '{"model_id":"bytedance/seedance-2.0/fast/image-to-video"}'
node <skill>/scripts/ds.mjs price bytedance/seedance-2.0/fast/image-to-video              # just runnable + price unit
```
`get-model` returns the input schema (field names, lengths, sizes) and `pricing` (a unit price and its unit: per image, per second, per 1000 tokens). It must say `runnable: true`. Under heavy load the price lookup can fail and read `runnable: false` for a moment; read it again before giving up on a model. Write each call in `spend.md` with the price you read; when a finished job reports `costUsd`, write that too. The account's usage page has the exact charges.

## The defaults

| The film needs | Model or endpoint | Price read on 14 Dec 2026 |
|---|---|---|
| Real-looking pictures | `google/nano-banana-3` (text only), `google/nano-banana-3/edit` (with reference pictures in `image_urls`) | by tokens; a 1K picture was about $0.05 (the result's `usage.cost`) |
| Moving shots | `bytedance/seedance-2.0/fast/image-to-video` (480p or 720p, 4 to 15 s); `bytedance/seedance-2.0/us/image-to-video` for 1080p or 4K (about $0.014 per 1000 tokens) | per 1000 video tokens; a 4 s 720p clip is about $1 |
| A voice | `elevenlabs/generate-speech` (voices: `elevenlabs/list-voices`) | per character, about $0.005 for a 100-character line |
| A real-world sound effect (rain, a crowd, a door) | `fal-ai/elevenlabs/sound-effects/v2` | per second, under a cent for a short sound |
| A song or an instrumental | `fal-ai/minimax-music/v2.6` (`prompt`, `lyrics` with `[Verse]`, `[Chorus]` tags, or `is_instrumental: true`) | per song, about $0.15 |

Hits, whooshes and clicks stay in code (`scripts/sfx.mjs`), and a bed under narration stays in code (`scripts/music.mjs`): free and frame-exact.

## Making them

`scripts/ds.mjs` submits a job, waits for it, and downloads the result. It sends a job again only when the provider refused it as busy (a 429, not charged). Write each request body to a JSON file first and pass the file, so a prompt with an apostrophe ("can't") cannot break the shell quoting:
```bash
cat > still.json <<'JSON'
{"prompt":"...","aspect_ratio":"16:9","resolution":"2K","output_format":"jpeg","num_images":1}
JSON
node <skill>/scripts/ds.mjs run google/nano-banana-3 still.json still.jpg
# shot.json:  {"prompt":"...","image_url":"<url of the approved still>","duration":"4","resolution":"720p","aspect_ratio":"16:9","generate_audio":false}
node <skill>/scripts/ds.mjs run bytedance/seedance-2.0/fast/image-to-video shot.json shot.mp4
node <skill>/scripts/ds.mjs speech lines.txt vo-take.mp3 <voice_id>            # the words go in a text file
# rain.json:  {"text":"light rain on a window","duration_seconds":3}
node <skill>/scripts/ds.mjs run fal-ai/elevenlabs/sound-effects/v2 rain.json rain.mp3
# song.json:  {"prompt":"warm upbeat indie pop, 100 bpm, ...","is_instrumental":true}
node <skill>/scripts/ds.mjs run fal-ai/minimax-music/v2.6 song.json song.mp3
```
Each `run` prints `{file, url, jobId}` (and `costUsd` when the job reports it). It waits up to 20 minutes (set `DS_WAIT_MIN=30` for longer). If it stops waiting, the job is still running: collect it with the `fal/get-result` command it prints, and never submit it again, or it is paid twice. A failed, errored or cancelled job stops it with the provider's message. The `url` of an approved still is what the video model takes as its start picture, so nothing has to be uploaded. A local picture can be passed as a `data:image/jpeg;base64,...` URL instead.

The raw calls, if you need a field `ds.mjs` does not cover:
```bash
deepspace integrations invoke fal/run-model --json -y -f job.json   # job.json: {"model_id":"google/nano-banana-3","input":{"prompt":"..."},"maxCostUsd":3} -> data.jobId
deepspace integrations invoke fal/get-result --json -y -d '{"request_id":"<jobId>"}'   # every ~6 s, for at most 20 minutes, until data.status is COMPLETED (media in data.output); FAILED, ERROR or CANCELLED is final
deepspace integrations invoke elevenlabs/generate-speech --json -y -f speech.json   # speech.json: {"text":"...","voice_id":"..."}; data.audioUrl is a data URL: decode it to a file
```
`maxCostUsd` is a hold, not the price: the job is charged its real cost. Models priced per compute second or per "unit" (Nano Banana) need a hold of at least $2; `ds.mjs` holds $5 (enough for a 15 s 720p Seedance clip) unless you pass another number.
