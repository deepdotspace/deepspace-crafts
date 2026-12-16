# Optional presenter overlay

Only use a real person's photo when the user explicitly requests a presenter and is authorized to use that photo. Collect the image, selected voice, placement and style (bottom cutout, circular badge or full-frame cameo). An incidental reference image is not a presenter request. Before paid work verify `ffmpeg`, `ffprobe`, Python `numpy` and `PIL`, the required video filters, and current fal schemas for `openai/gpt-image-2.5/sunburst/edit`, `google/gemini-omni-flash/v1.1/image-to-video` and `fal-ai/elevenlabs/voice-changer`. Stop if a required operation is unavailable.

Generate a clean, uniformly green background version of the photo, preserving the person's appearance, with `deepspace_media.py fal --model openai/gpt-image-2.5/sunburst/edit` and an input of `{"prompt":"<instruction>","image_urls":["presenter.jpg"]}` (local paths are sent inline). Inspect it. Generate one talking clip per planned block with `deepspace_media.py fal --model google/gemini-omni-flash/v1.1/image-to-video`, using that prepared image as `image_url` and the exact block narration as spoken dialogue in the prompt, with `duration` set to the block length the schema allows. For a full block start with a concise line and measure the actual speech: it must finish within the assembly window. Rewrite a failing line and retry within the normal three-attempt limit; never speed up speech. Inspect the first result and check each talking clip's words and timing. Revoice each completed talking clip to the selected voice: extract its audio (`ffmpeg -i talk.mp4 -vn talk.wav`), run `deepspace_media.py fal --model fal-ai/elevenlabs/voice-changer` with `{"audio_url":"talk.wav","voice":"<voice name or id>"}`, and mux the result back onto the clip with `ffmpeg -i talk.mp4 -i talk_voice.mp3 -map 0:v -map 1:a -c:v copy -shortest talk_revoiced.mp4`; do not also generate separate narration for the same block.

For each clip, check and remove a frozen opening with the prepared reference image, then composite it on the matching background clip:

```bash
bash "$SKILL_DIR/scripts/trim_static_head.sh" talk.mp4 talk_trimmed.mp4 presenter_reference.png
bash "$SKILL_DIR/scripts/presenter_composite.sh" background.mp4 talk_trimmed.mp4 presenter_block.mp4 --style cutout --pos br
```

A frozen clip, failed matte, missing extracted voice or failed QC receipt blocks delivery. Review the person's identity, the key, lip sync, and legibility. Use the script's extracted `_voice.wav` with its matching composite for assembly. If requested, also assemble a clean version without the overlay using the same voice takes. Do not claim identity or lip-sync verification from a technical receipt alone.
