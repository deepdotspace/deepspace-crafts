# Narrated picture story

Use this path when the user explicitly requests still scenes or a picture story: a second-person POV story, an "every rank" ladder, or a documentary told over stills. Preserve the requested topic, character identity, style, aspect ratio, duration, narration language and voice. Use a persistent working directory and save every receipt the helper prints. Each still is held for a few seconds under a slow Ken Burns zoom, so plan one beat for every 4 to 7 seconds of narration.

Write one continuous narration and a sequence of numbered beats in `story.json`: `{"beats":[{"n":1,"phrase":"..."},{"n":2,"phrase":"..."}]}`. Research factual topics and retain sources. Generate one continuous take with the selected voice, with no speed adjustment. The take comes with its own word timings, so no transcription step is needed:

```bash
python3 -c 'import json; print(" ".join(b["phrase"] for b in json.load(open("story.json"))["beats"]))' > narration.txt
python3 "$SKILL_DIR/scripts/deepspace_media.py" speech --voice-id "$VOICE_ID" \
  --text-file narration.txt --output narration.mp3 --words words.json
```

Measure it (the receipt prints `seconds`). If it differs from the requested duration by more than the larger of three seconds and ten percent, rewrite the text and retry at most twice; never change the requested duration. For long narration, join a few completed same-voice paragraph takes in order without changing their speed, and shift each take's word timings by its start.

Before generating scene images, build the frame timeline from the finished take. A reusable style or character reference may be prepared earlier; scene frames must follow the completed timeline:

```bash
python3 "$SKILL_DIR/scripts/build_scene_timeline.py" --script story.json \
  --timestamps words.json --audio-duration "$MEASURED_SECONDS" \
  --requested-duration "$REQUESTED_SECONDS" --out timeline.json
```

The timeline gives each beat one frame, and splits a beat longer than about seven seconds into a new frame plus a variation of it. A beat may set `change_only` to describe what the variation changes.

Create the style and character references first: one text-only reference sheet that shows the recurring character from several angles in the chosen style, made with `deepspace_media.py image`. Inspect it before any scene. Then generate a distinct numbered image for every frame in `timeline.json`, in the video's aspect ratio, passing the character sheet as the first `--image`:

```bash
python3 "$SKILL_DIR/scripts/deepspace_media.py" image --aspect-ratio 16:9 \
  --image hero-sheet.png --output frames/frame001.png < prompts/frame001.txt
```

Start each prompt by naming the reference ("Image 1 is the character reference sheet: keep this exact character"), then describe the scene, and end with the same style sentence on every frame, including "no text, no letters, no logos". For each declared variation, also pass the preceding frame's result `url` from its receipt as the second `--image`, not a downloaded file or new copy, and describe only the intended change. Store each completed result as `frameNNN.png` and keep its receipt. Do not claim a variation used a reference that was not supplied to its generation. Inspect the pictures against the narration and the character sheet, and repair only failed or incorrect frames. Never repeat one picture to satisfy the count.

Make `results.json` with `{"results":[...]}`, containing each frame's printed receipt with its matching `output_slot` (`frame-001`, ...) added. Keep its `job_id`, `status`, `url` and `references` unchanged so the binder can verify variation references from the receipt. Bind it and assemble:

```bash
python3 "$SKILL_DIR/scripts/bind_scene_frame_results.py" --manifest timeline.json \
  --results results.json --out bound.json
bash "$SKILL_DIR/scripts/assemble_slides.sh" --audio narration.mp3 --timeline bound.json \
  --frames-dir frames --blocks "$FRAME_COUNT" --requested-seconds "$REQUESTED_SECONDS" --out final.mp4
```

The assembler gives every still a slow Ken Burns zoom (10 percent over its hold, alternating in and out; `--zoom 0.06` for calmer, `--zoom 0` for none) and verifies ordering, references, aspect, distinct frames, hold length, duration and decode. Stop on a failed check. Add a requested music bed with `--music`, made for example with `deepspace_media.py fal --model sonilo/v1.1/text-to-music` and an input of `{"prompt":"<instrumental description>","duration":<seconds>}`. If captions were requested, time them from the narration's own words and burn them as described in `references/captions.md`:

```bash
python3 "$SKILL_DIR/scripts/audio_to_captions.py" narration.mp3 --timestamps words.json \
  --script story.json --max-words 4 --max-chars 32 --srt captions.srt
bash "$SKILL_DIR/scripts/burn_captions.sh" --in final.mp4 --srt captions.srt --out final_captioned.mp4
```

Watch frames from the result and listen to it: verify three points in the result against the script, then deliver the actual final file.
