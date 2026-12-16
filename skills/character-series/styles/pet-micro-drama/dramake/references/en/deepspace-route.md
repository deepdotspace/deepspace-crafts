# Running Dramake on DeepSpace

This fork's default execution surface is DeepSpace. Every paid still, shot, voice line, score and transcript goes through `deepspace integrations invoke`, so the user needs no fal, ElevenLabs or other provider keys. Usage is billed to their DeepSpace account at the provider's cost. Story, canon, QA and assembly stay local (Python and ffmpeg). The rest of Dramake is unchanged: the user may still pick another surface, and this file is just the route card for this one.

## Before you start

Run `deepspace auth whoami`. If it fails, ask the user to run:

```bash
npm install -g deepspace
deepspace auth login
```

## Route card (checked 2026-12-15 with `fal/get-model`)

Re-check with `fal/get-model` before a run. Its `runnable` flag can read `false` while fal is rate-limiting; wait and ask again before treating a route as missing.

| Dramake need | DeepSpace call | Price as listed | Notes |
|---|---|---|---|
| Cast, prop and location masters | `fal/run-model` `google/nano-banana-3` | about $0.07 per 2K still | Text only. Put "exactly N characters" and "no text, no logos" in every prompt. |
| Reference-locked keyframes and start frames | `fal/run-model` `google/nano-banana-3/edit` | about $0.05 to $0.07 per 1K still | `image_urls` takes the approved cast sheet; say the sheet controls identity only. |
| Economy shots (Seedance 2.0 Fast class) | `bytedance/seedance-2.0/mini/image-to-video` | $0.007 per 1000 tokens, about $0.15/s at 720p | 4 to 15 s, 480p or 720p, `generate_audio` costs the same either way. |
| Balanced shots | `bytedance/seedance-2.0/fast/image-to-video` · `bytedance/seedance-2.0/us/image-to-video` | $0.0112 · $0.014 per 1000 tokens | `/us/` exists only for standard 2.0, not for mini or fast. |
| Multi-reference shots | `bytedance/seedance-2.0/mini/reference-to-video` | $0.007 per 1000 tokens | |
| Seedance 2.5 class (premium dialogue, edit/extend) | `bytedance/seedance-2.5/image-to-video` · `/reference-to-video` · `/flash/...` · `/us/...` | $0.0214 per 1000 tokens (flash $0.014) | |
| Wan 3 class long blocks | `alibaba/wan-3.0/image-to-video` · `/reference-to-video` · `alibaba/wan-3.0-prime/...` | $0.05/s | |
| MiniMax H3 class hero inserts | `minimax/h3/image-to-video` · `minimax/h3-max/image-to-video` | $0.05/s (H3) | |
| Kling 3 Omni class | `fal-ai/kling-video/o3/standard/reference-to-video` | $0.14/s | |
| Character voices (external dubbing) | `elevenlabs/generate-speech` · `elevenlabs/generate-speech-with-timestamps` | $0.000052 per character; `eleven_v3`, `eleven_v4` and `eleven_multilingual_v2` cost twice that | Returns a data URL. `eleven_v3` reads audio tags such as `[whispers]` or `[crying]`. |
| Voice casting | `elevenlabs/list-voices` | $0.0013 | The ElevenLabs Default voices (Jessica, Chris, Laura, Lily, Sarah and others) retire on 2026-12-31, and speech calls with them return a `warning`. Cast recurring characters from voices without one. |
| ASR check of lines and the final mix | `fal-ai/elevenlabs/speech-to-text/scribe-v2` | $0.008 per minute | Diarized words with timestamps. |
| Score bed | `cassetteai/music-generator` | $0.02 per minute | Input `prompt` and `duration` in seconds. |

Seedance tokens are about `width × height × 24 fps × seconds / 1024`, so one 720×1280 second is about 21,600 tokens. Models priced per unit or per minute refuse a `maxCostUsd` hold under $2; the hold is released down to the actual cost.

## Helper script

`scripts/deepspace_media.py` wraps the calls below with the call rules already applied, and prints one JSON line per job (`request_id`, `url`, `out`, `cost_usd`) to copy into `generation-jobs.csv`. Local files are sent inline as data URLs. Add `--dry-run` to show the exact request before payment.

```bash
python3 scripts/deepspace_media.py image --prompt-file cast.txt --aspect 16:9 --out refs/cast-sheet.jpg
python3 scripts/deepspace_media.py image --prompt-file s1.txt --ref refs/cast-sheet.jpg --resolution 1K --out frames/s1.jpg
python3 scripts/deepspace_media.py video --image frames/s1.jpg --prompt-file m1.txt --duration 4 --out shots/s1.mp4
python3 scripts/deepspace_media.py speech --model eleven_v3 --voice VOICE_ID --text "[whispers] Meet me at the hideaway." --out audio/l4.mp3
python3 scripts/deepspace_media.py transcribe deliverables/final.wav
python3 scripts/deepspace_media.py result REQUEST_ID --out shots/s1.mp4   # recover; never resubmit
```

`costUsd` settles a few seconds after `COMPLETED` and later polls stop repeating it, so the helper re-polls briefly and prints it once. Record it in the spend ledger right away. Seedance cost is deterministic (tokens × price), so a missed figure can be recomputed from the output duration.

## Raw CLI calls

Write the body to a file and pass `-f`. Never paste user text inside a single-quoted `-d '...'`: one apostrophe breaks the quoting.

```bash
cat > body.json <<'EOF'
{"model_id": "bytedance/seedance-2.0/mini/image-to-video",
 "input": {"prompt": "...", "image_url": "https://...", "duration": "4", "resolution": "720p",
           "aspect_ratio": "9:16", "generate_audio": true},
 "maxCostUsd": 3}
EOF
deepspace integrations invoke fal/run-model --json -y -f body.json        # -> data.jobId
echo '{"request_id": "<jobId>"}' > poll.json
deepspace integrations invoke fal/get-result --json -y -f poll.json       # until data.status is COMPLETED
```

Media URLs are in `data.output` (`images[0].url` or `video.url`). Speech returns `data.audioUrl` as a data URL; decode it to a file.

## Call rules

- **Polling:** bound it, 5 minutes for stills and 20 for video, and treat `FAILED`, `ERROR` and `CANCELLED` as final.
- **Retries:** retry a paid submit only when the platform clearly refused it (429, rate limit). A timeout or "fetch failed" makes the job `unknown` (see [production-operations-and-recovery.md](production-operations-and-recovery.md)): recover it by request id, never resubmit blindly.
- **OpenAI:** don't route through `openai/*` or `speech/*`; use the fal-hosted equivalents above.

## Recipe: reference-locked vertical microdrama

This is the route the 2026-12-15 demo films used: two 9:16 episodes of about 32 seconds, six shots each, roughly $4.50 to $5 per episode including one reshoot.

1. Approve the story, block plan and lines first, then write `cost-plan.csv` and run `estimate_cost.py`.
2. One cast sheet with Nano Banana 3: every recurring character side by side, full body, plain background, exact cast count, no text.
3. One start frame per shot with Nano Banana 3 Edit, the sheet as the only reference. Inspect all frames side by side for identity, wardrobe and cast count before paying for motion.
4. Cast one non-retiring ElevenLabs voice per character, generate the lines, and check them with Scribe. Size each shot to its line (a 2.5 s line fits a 4 s shot).
5. Animate each approved frame with Seedance 2.0 mini, 720p, `generate_audio: true`, and put the exact line in the prompt (`says: "..."`). The model then moves the right mouth in time with its own reading. Check the first shot's look and settled cost before batching the rest.
6. In assembly, transcribe each shot's native audio to find where the line starts, place the ElevenLabs line there, and drop the native track so no second voice leaks in. Add a score bed, and add titles and captions in post (rule 7).
7. Transcribe the final mix, inspect a contact sheet, then run `check_export.py --require-audio`.

## Observed on 2026-12-15 (one run each, not guarantees)

- A single cast sheet passed as the only `image_urls` reference kept three fruit characters and three animal characters consistent across six start frames each, and Seedance mini held them through motion.
- With the line written into the prompt, Seedance's own reading matched the script word for word in all eleven dialogue shots, so its first-word time was a reliable anchor for the ElevenLabs line.
- A Doberman bodyguard in a suit came out with human hands, in one shot and again in a replacement start frame. Cats in suits kept white cat paws. Inspect hands in every suited-animal shot; dropping the dog or keeping its paws out of frame fixed it.
- A flat-faced Persian drifted toward a longer muzzle in one close-up; wardrobe and props kept her readable.

