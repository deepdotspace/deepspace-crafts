# Pipeline: copy-paste scripts (bash 3.2 safe)

Set these once. `NAMES` is the ordered section ids; the last is the hero/finale.

```bash
WORK=/tmp/scroll-world           # scratch dir for prompts, sources, frames
ASSETS=./assets                  # where the site reads stills (webp) + clips (mp4)
mkdir -p "$WORK" "$ASSETS/vid"
NAMES="farm kitchen shop delivery plaza finale"   # <-- your section ids, in order

# Chain video model — ONE for every chained clip (SKILL Step 4 roster). All are Seedance 2.0
# on fal, run through DeepSpace, and all accept a start image AND an end image (image_url +
# end_image_url), so every tier frame-locks seams. Check the schema before a build:
#   deepspace integrations invoke fal/get-model --json -y -d '{"model_id":"<model>"}'
VTIER=standard
case "$VTIER" in                                     # (bash 3.2 safe)
  draft) VMODEL=bytedance/seedance-2.0/mini/image-to-video; VRES=480p  ;;  # cheap frame-locked previz
  final) VMODEL=bytedance/seedance-2.0/us/image-to-video;   VRES=1080p ;;  # full model, 1080p
  *)     VMODEL=bytedance/seedance-2.0/fast/image-to-video; VRES=720p  ;;  # standard (default)
esac
DIVE_DUR=8; CONN_DUR=5
```

Every model call goes through the DeepSpace CLI (`deepspace integrations invoke`), billed to
the user's DeepSpace account — no Higgsfield, Monid or fal key. Runs are fire-and-poll and take
minutes, so launch the whole script with your tool's background/detached mode and poll the
progress log; never block the foreground.

## 0. DeepSpace helpers (source these first)

```bash
# fire-and-poll one fal run: body JSON file in, final get-result JSON out.
# A submit is retried only when DeepSpace clearly refused it (429 / rate limit). After a dropped
# connection or timeout the job may already be running, so it is reported, never resubmitted
# (a second submit would bill a second clip). Polling stops after DS_POLL_MIN minutes (default 20).
ds_run() { # bodyJson outJson
  jid=""
  for try in 1 2 3 4 5; do
    deepspace integrations invoke fal/run-model --json -y -f "$1" > "$2.job" 2>&1
    jid=$(jq -r '.data.jobId // empty' "$2.job" 2>/dev/null); [ -n "$jid" ] && break
    grep -qiE '429|rate limit' "$2.job" || break; sleep $((try * 10))
  done
  [ -z "$jid" ] && { cp "$2.job" "$2"; echo "submit failed, not retried: $(head -c 300 "$2")" >&2; return 1; }
  for poll in $(seq $(( ${DS_POLL_MIN:-20} * 10 ))); do
    sleep 6
    deepspace integrations invoke fal/get-result --json -y -d "{\"request_id\":\"$jid\"}" > "$2" 2>&1
    case "$(jq -r '.data.status // empty' "$2" 2>/dev/null)" in COMPLETED|FAILED|ERROR|CANCELLED) return ;; esac
  done
  echo "job $jid still running after ${DS_POLL_MIN:-20} min; check it later with fal/get-result" >&2
  return 1
}

# a local frame -> a data-URI file fal can read (JPEG, max 1536 wide). Written to a file and
# read with jq --rawfile, because a few hundred KB of base64 overflows a shell argument.
frame_uri() { # localPng uriFile
  ffmpeg -v error -y -i "$1" -vf "scale='min(1536,iw)':-2" -q:v 2 "$2.jpg"
  printf 'data:image/jpeg;base64,%s' "$(base64 < "$2.jpg" | tr -d '\n')" > "$2"
}

# download the result file and echo the billed cost (fal's actual cost; it can settle a few
# seconds after COMPLETED, so "pending" just means re-poll fal/get-result later to read it)
ds_fetch() { # outJson jqPath dest label
  url=$(jq -r "(.data.output$2) // empty" "$1")
  [ -n "$url" ] && curl -fsSL "$url" -o "$3" \
    && echo "$4 ok (\$$(jq -r '.data.costUsd // "pending"' "$1"))" \
    || echo "$4 FAIL ($(jq -c '.data.error // .error // .data.status' "$1"))"
}
```

## 1. Scene stills (Step 2)

Write one prompt file per section to `$WORK/still_<name>.txt` (see prompts.md), then:

```bash
gen_still() { # name
  jq -n --rawfile p "$WORK/still_$1.txt" \
    '{model_id:"openai/gpt-image-2", maxCostUsd:2,
      input:{prompt:$p, image_size:{width:2016, height:1344}, quality:"high", output_format:"png", num_images:1}}' \
    > "$WORK/still_$1.body.json"
  ds_run "$WORK/still_$1.body.json" "$WORK/still_$1.json"
  ds_fetch "$WORK/still_$1.json" '.images[0].url' "$WORK/still_$1.png" "still $1"
}
for n in $NAMES; do gen_still "$n" & done ; wait
```

Fallback (character/cartoon-heavy briefs, or if `openai/gpt-image-2` is refused): the same
function with `{model_id:"google/nano-banana-3", input:{prompt:$p, aspect_ratio:"3:2",
resolution:"2K", output_format:"png", num_images:1}}`. Use one model for all N stills.

Codex variant (STILLS_SOURCE=codex, SKILL Step 1.7 — subscription-billed; ~1–3 min each,
parallelize in small batches):

```bash
gen_still_codex() { # name   (< /dev/null is REQUIRED for parallel calls — see SKILL Gotchas)
  codex exec -C "$WORK" -s workspace-write --skip-git-repo-check \
    'Use the image generation tool ($imagegen) to generate: '"$(cat "$WORK/still_$1.txt")"' Wide 3:2 landscape, high resolution. Save it as ./still_'"$1"'.png. Do not do anything else.' \
    > "$WORK/still_$1.codex.log" 2>&1 < /dev/null
  [ -f "$WORK/still_$1.png" ] && echo "still $1 ok (codex)" || echo "still $1 FAIL (see .codex.log)"
}
```

Convert to webp for the site (and optionally run knockout.py first for transparency):

```bash
for n in $NAMES; do cwebp -quiet -q 84 -resize 1800 0 "$WORK/still_$n.png" -o "$ASSETS/$n.webp"; done
```

Review the stills for cohesion before continuing. Re-roll any off-style one; to lock style,
re-generate it on `openai/gpt-image-2/edit` with an approved still as the reference
(`image_urls:[<frame_uri of still_<good>.png>]`, same prompt).

## 2. Dive-in clips (Step 4)

Prompt files at `$WORK/dive_<name>.txt`. Start image = the solid-bg still PNG.

```bash
gen_dive() { # name
  frame_uri "$WORK/still_$1.png" "$WORK/uri_still_$1"
  jq -n --rawfile p "$WORK/dive_$1.txt" --rawfile s "$WORK/uri_still_$1" \
        --arg m "$VMODEL" --arg r "$VRES" --arg d "$DIVE_DUR" \
    '{model_id:$m, maxCostUsd:8,
      input:{prompt:$p, image_url:$s, resolution:$r, duration:$d,
             aspect_ratio:"16:9", generate_audio:false}}' > "$WORK/dive_$1.body.json"
  ds_run "$WORK/dive_$1.body.json" "$WORK/dive_$1.json"
  ds_fetch "$WORK/dive_$1.json" '.video.url' "$WORK/dive_$1.mp4" "dive $1"
}
for n in $NAMES; do gen_dive "$n" & done ; wait
```

Re-roll individual failures (rate limits and transient errors are common):
`gen_dive shop`  (just that one).

## 3. Extract boundary frames — the seam handoff (Step 5)

For each adjacent pair, the connector's start = dive_i's LAST frame, end = dive_{i+1}'s
FIRST frame — extracted from the **rendered videos**, never the stills.

```bash
set -- $NAMES
prev=""
for n in "$@"; do
  ffmpeg -v error -ss 0 -i "$WORK/dive_$n.mp4" -frames:v 1 -q:v 2 "$WORK/first_$n.png"      # establishing
  ffmpeg -v error -sseof -0.15 -i "$WORK/dive_$n.mp4" -frames:v 1 -q:v 2 "$WORK/last_$n.png" # interior
done
```

## 4. Connector clips (Step 5)

Prompt files at `$WORK/conn_<i>.txt` (i = 1..N-1). Iterate adjacent pairs:

```bash
gen_conn() { # i startPng endPng          (end_image_url pins the seam on both sides)
  frame_uri "$2" "$WORK/uri_conn$1_start"; frame_uri "$3" "$WORK/uri_conn$1_end"
  jq -n --rawfile p "$WORK/conn_$1.txt" --rawfile s "$WORK/uri_conn$1_start" \
        --rawfile e "$WORK/uri_conn$1_end" --arg m "$VMODEL" --arg r "$VRES" --arg d "$CONN_DUR" \
    '{model_id:$m, maxCostUsd:6,
      input:{prompt:$p, image_url:$s, end_image_url:$e, resolution:$r, duration:$d,
             aspect_ratio:"16:9", generate_audio:false}}' > "$WORK/conn_$1.body.json"
  ds_run "$WORK/conn_$1.body.json" "$WORK/conn_$1.json"
  ds_fetch "$WORK/conn_$1.json" '.video.url' "$WORK/conn_$1.mp4" "conn $1"
}
set -- $NAMES ; i=0 ; prev=""
for n in "$@"; do
  if [ -n "$prev" ]; then i=$((i+1)); gen_conn "$i" "$WORK/last_$prev.png" "$WORK/first_$n.png" & fi
  prev="$n"
done ; wait
```

## 5. Encode everything for scrubbing (Step 6)

Native resolution (whatever the tier rendered: 480p draft, 720p standard, 1080p final —
never upscale, encode what ffprobe reports), crf 20, GOP 8, light sharpen, no audio,
faststart. Same for dives + connectors.

```bash
enc() { ffmpeg -v error -y -i "$1" -an -vf "unsharp=5:5:0.8:5:5:0.0" \
  -c:v libx264 -preset slow -crf 20 -pix_fmt yuv420p \
  -g 8 -keyint_min 8 -sc_threshold 0 -movflags +faststart "$2"; echo "enc $2 $(du -h "$2"|cut -f1)"; }

for n in $NAMES; do enc "$WORK/dive_$n.mp4" "$ASSETS/vid/$n.mp4"; done
i=0; for f in "$WORK"/conn_*.mp4; do i=$((i+1)); enc "$f" "$ASSETS/vid/conn$i.mp4"; done
```

Now the engine config's `sections[k].clip = assets/vid/<name>.mp4` and
`connectors = [assets/vid/conn1.mp4, …]` (length N-1, in order).

## 6. Centre-crop mobile encodes — FALLBACK ONLY, not the mobile version

**The mobile version is the native 9:16 portrait chain (§6b).** This section's crop
encodes exist for one case: the user opted into mobile but the budget can't cover the
portrait chain — and shipping them must be called out and approved, never silent
(portrait phones will see the landscape film's centre ~26%). The encode mechanics
matter either way: scrubbing sets `currentTime` every frame, and a phone decoder's
**seek cost scales with how many frames it must decode from the nearest keyframe** — so
a 1080p `-g 8` master that scrubs fine on a laptop stutters on a phone. A **smaller
frame + tighter GOP** fixes that (and halves the bytes on cellular). The crop `-m.mp4`
sibling per clip:

```bash
# 720p, GOP 4 (twice the keyframes = ~half the seek-decode work), crf 23, same sharpen/faststart.
encm() { ffmpeg -v error -y -i "$1" -an -vf "scale=-2:720,unsharp=5:5:0.6:5:5:0.0" \
  -c:v libx264 -preset slow -crf 23 -pix_fmt yuv420p \
  -g 4 -keyint_min 4 -sc_threshold 0 -movflags +faststart "$2"; echo "encm $2 $(du -h "$2"|cut -f1)"; }

for n in $NAMES; do encm "$WORK/dive_$n.mp4" "$ASSETS/vid/$n-m.mp4"; done
i=0; for f in "$WORK"/conn_*.mp4; do i=$((i+1)); encm "$f" "$ASSETS/vid/conn$i-m.mp4"; done
```

Wire the variants in the engine config — the engine serves them automatically on phones,
falling back to the desktop `clip` when a mobile one is absent:

```js
sections[k].clipMobile = 'assets/vid/<name>-m.mp4';
connectorsMobile = ['assets/vid/conn1-m.mp4', …];   // length N-1, in order
```

If phone scrubbing still stutters, tighten the GOP further (`-g 2`, or `-g 1` for all-intra
= instant seeks at the cost of larger files); if cellular weight is the bigger worry, raise
`crf` (24–26) or drop to `scale=-2:600`. If the master is already 720p (the standard tier),
the mobile encode still pays off — the tighter GOP is what makes phone seeks cheap. All-mobile encodes stay 16:9 — the engine
centre-crops them; see the portrait note in SKILL Step 8 / prompts.md.

## 6b. Native 9:16 portrait chain — THE mobile version (Step 1.6 opt-in)

When the user opts into mobile, this is what they get: a **parallel 9:16 chain** rendered
natively for phones and shipped as the mobile variants — never the §6 crops (those are the
no-budget stopgap). Same seam laws as the main chain — the portrait chain frame-locks
against its own rendered frames, never the landscape ones. Budget ~2N-1 video gens +
re-rolls (interiors trip the NSFW filter in portrait too); state the cost at the
Step 1.6 interview.

1. **Portrait start canvases.** Don't hand the video model a 3:2 still and hope: composite
   each scene onto a 1080×1920 canvas in the page bg colour (island at ~94% width, visual
   centre at ~45% height). The render then opens exactly on what the portrait poster shows.
   For knocked-out stills, composite the RGBA over the bg colour first.
2. **Dives/legs**: same prompt templates with a portrait clause up front ("Vertical
   portrait composition, the diorama centered with generous [bg] space above and below"),
   `aspect_ratio:"9:16"`, same model/params as the main chain. Review each last frame
   before chaining, as ever.
3. **Connectors**: extract first/last frames **from the 9:16 renders** and generate 9:16
   connectors between them. A native 9:16 scene mixed into cropped-16:9 neighbours pops at
   both seams — the portrait chain must be complete, not partial.
4. **Encode** with the §6 settings but portrait-oriented scale: `scale=720:-2` (720 wide),
   `-g 4`, crf 23 → these ARE the `-m.mp4` mobile files (and they replace any §6 crop
   stopgaps that shipped earlier).
5. **Posters**: extract each 9:16 dive's first frame → webp → wire as the section's
   `stillMobile` so the poster matches the portrait video's frame 0 (no landscape→portrait
   flash when the clip paints). Engine support: `sections[k].stillMobile`.

## Notes

- Result JSON lives at `$WORK/<clip>.json` (the job id in `<clip>.json.job`): the file URL is
  under `.data.output` (`.images[0].url` for stills, `.video.url` for clips) and the billed
  amount is `.data.costUsd`, which can land a few seconds after `COMPLETED` — re-poll
  `fal/get-result` with the job id to read it. Measured 2026-12: a 2K Nano Banana 3 still
  $0.078, a 6 s 720p standard-tier dive $1.46. Result URLs are temporary — the functions download immediately.
- Seedance tokens are `width × height × 24 × seconds / 1024`; fal lists $0.007 per 1k
  tokens on mini, $0.0112 on fast and $0.014 on the US full model, so an 8 s dive is about
  $0.52 draft (480p), $1.94 standard (720p) and $5.44 final (1080p); a 5 s connector about
  $0.33 / $1.21 / $3.40. Read `costUsd` off each clip rather than trusting these.
- **NSFW fallback across models**: if one clip keeps getting flagged on Seedance after
  re-rolls + prompt scrubbing, regenerate just that clip on Kling with the SAME start/end
  frames: `fal-ai/kling-video/v3/standard/image-to-video` takes `start_image_url`,
  `end_image_url`, `duration` and `generate_audio:false` (no `resolution` or `aspect_ratio`:
  its aspect follows the start frame). See SKILL Gotchas for the trade-off.
- **Previz on the cheap**: run the whole chain once with `VTIER=draft` (frame-locking intact,
  480p) to validate the journey and seams before spending on the full tier — because it's
  still seamless, the previz translates directly to the final render. Don't reach for
  reference-to-video models here: without a start/end image they can't hold a seam, so their
  output can't be chained (Step 4 rule).
- If a whole batch stalls, check `$WORK/*.json` for the error (`jq '.error // .data.error'`).
- Concurrency: fal's rate limit is shared, so launching ~3–5 runs at once is fine; more can
  trigger 429s — `ds_run` backs off and retries, but stagger big batches.
