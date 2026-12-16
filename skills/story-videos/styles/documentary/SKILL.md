---
version: 0.14.0
name: higgsfield-faceless-video
description: |
  Create a finished faceless explainer, documentary, illustrated story or children's music video through DeepSpace, or edit a previously created faceless video. Use when: "make a faceless video", "create a narrated explainer", "make a children's song video", "edit this faceless video". NOT for: a single silent clip, ads or UGC, unrelated footage edits, or script-only requests.
argument-hint: "[topic or source] [duration] [language] [aspect ratio]"
allowed-tools: Bash
---

# Faceless video

Create one finished video with a consistent visual style and narration. Every paid generation runs through DeepSpace with the bundled `scripts/deepspace_media.py`. For an illustrated explainer use deliberate, diagram-led scenes; for a story or documentary adapt the pacing and visuals to the brief. Do not treat an explainer as a request for rapid cuts. Preserve choices and assets supplied by the user.

## Before you start

1. Run `deepspace auth whoami`. If it fails, ask the user to run:
   ```bash
   npm install -g deepspace
   deepspace auth login
   ```
   Usage is billed to their DeepSpace account at the provider's cost, so they need no fal, ElevenLabs or Higgsfield keys or credits.
2. Resolve `SKILL_DIR` to this skill's installed directory. Every generation goes through:
   ```bash
   python3 "$SKILL_DIR/scripts/deepspace_media.py" --help
   ```
   It calls `deepspace integrations invoke` underneath: `image` makes Nano Banana 3 stills on fal (`google/nano-banana-3`, or `google/nano-banana-3/edit` when a character, style or earlier frame is passed with `--image`), `speech` makes ElevenLabs narration with word timings (`elevenlabs/generate-speech-with-timestamps`), and `fal` runs any other fal model from a JSON input file (motion clips, music, songs, voice changes). It polls for at most 5 minutes per image and 20 per clip, retries a paid submit only when the platform refuses it with a rate limit, and never resubmits after a timeout, because the first job may still be running and billed.
3. Write prompts and request bodies to files and pass them by path or stdin, never inside a single-quoted shell string; a word like "can't" breaks the quoting.

Models used by the original Higgsfield version map to DeepSpace as follows. `seed_audio` narration and `elevenlabs_v4` dialogue become ElevenLabs `speech`; `seed_audio` songs become `bytedance/seed-audio-1.5/text-to-audio`; `minimax_h3` becomes `minimax/h3/image-to-video`; `sonilo_music` becomes `sonilo/v1.1/text-to-music`; `gpt_image_2_5` becomes `openai/gpt-image-2.5/sunburst/edit`; `gemini_omni_flash_1_1` becomes `google/gemini-omni-flash/v1.1/image-to-video`; `voice_change` becomes `fal-ai/elevenlabs/voice-changer`. Higgsfield's closed style-preset catalog is not available; use `references/styles.md` and the user's own references instead.

Choose the requested mode before generating: illustrated explainers use `references/production.md`; fast-cut channel motion uses `references/channel-motion.md`; stills and picture stories use `references/picture-story.md`; a sung children's music video uses `references/song.md`; explicitly requested talking characters use `references/talking-characters.md`; a requested presenter overlay uses `references/presenter.md` alongside the motion workflow; edits to a previously generated video use `references/editing.md`. A request for background music alone is not a song request. Never infer a presenter from an incidental photo.

When the brief supplies `animation_mode`, treat `fully_animated` as motion and `scene_based` as stills without asking again. Resolve song intent from the complete brief, including topic and script; an explicitly sung children's video uses song mode even when a voice is supplied. Preserve the production mode when continuing or editing an existing video.

## Before spending

Resolve missing topic, approximate duration, aspect ratio, language, visual style, voice, music and subtitle choices. Never invent a voice ID: list current voices with `deepspace integrations invoke elevenlabs/list-voices --json -y -d '{}'` and pick one by its name and description. Confirm photo roles before using reference images. Honor the requested duration; never silently round it up.

Keep all work in a persistent session directory, not the skill directory. Before generation verify `deepspace auth whoami`, `ffmpeg`, `ffprobe`, `python3` with Pillow, `curl`, and `awk`, and inspect the live schema of each planned fal model with `deepspace integrations invoke fal/get-model --json -y -f body.json` where `body.json` is `{"model_id":"<model>"}`; it must report `runnable: true`. Estimate costs from its `pricing` (and ElevenLabs at about $0.0001 per character with `eleven_v4`) and tell the user before generation. If any required stage, model, dependency, or requested feature is unavailable, explain and stop before paid work.

Read `references/production.md` for the generation, assembly, QC, recovery and delivery procedure. For subtitles, read `references/captions.md` and check its dependencies before paid generation. Read `references/creative.md` for style, assets, long-form planning and review, `references/styles.md` for style guidance, and `references/prompts.md` when writing the scene plan. The executable helper `scripts/assemble_blocks.sh` assembles ordered video/audio pairs without changing speech speed; read its usage before running it. The previous skill name is supported for existing installations.
