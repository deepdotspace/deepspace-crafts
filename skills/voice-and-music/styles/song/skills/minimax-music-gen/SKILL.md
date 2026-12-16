---
name: minimax-music-gen
description: >
  Use when user wants to generate music, songs, or audio tracks. Triggers on any request
  involving music creation, song writing, lyrics generation, audio production, or covers.
  Also triggers when user provides lyrics and wants them turned into a song, or describes
  a mood/scene and wants background music. Supports multilingual triggers — match equivalent
  phrases in any language. Do NOT use for music playback of existing files, music theory
  questions, or music recommendation without generation.
license: MIT
metadata:
  version: "1.1"
  category: creative
---

# MiniMax Music Generation Skill

Generate songs (vocal or instrumental) with MiniMax Music, run through DeepSpace's fal
integration. Supports two creation modes: **Basic** (one-sentence-in, song-out) and
**Advanced Control** (edit lyrics, refine prompt, plan before generating).

## Prerequisites

- **DeepSpace CLI** (required): music generation runs through `deepspace integrations invoke`.

  **Before you start**, check that it is installed and signed in:
  ```bash
  deepspace auth whoami
  ```
  If that fails, ask the user to run:
  ```bash
  npm install -g deepspace
  deepspace auth login
  ```
  Each song is billed to the user's DeepSpace account at fal's price for MiniMax Music
  (about $0.15 per song), so no MiniMax API key is needed.

- **Audio player** (recommended): `mpv`, `ffplay`, or `afplay` (macOS built-in) for local
  playback. `mpv` is preferred for its interactive controls.

## Model

This skill uses `fal-ai/minimax-music/v2.6` (MiniMax Music 2.6) through `fal/run-model`:

- `lyrics_optimizer: true` auto-generates lyrics from the prompt (leave `lyrics` empty)
- `is_instrumental: true` makes an instrumental track
- `lyrics` takes user-provided lyrics (max 3,500 characters, `\n` between lines)
- `prompt` (10 to 2,000 characters) carries genre, mood, vocals, instruments, BPM, key and
  structure. There are no separate structured fields, so write them into the prompt.
- `audio_setting`: `{"format": "mp3", "sample_rate": 44100, "bitrate": 256000}` (defaults)

There is no length setting: the song runs as long as its lyrics need. Two short sections
give roughly 30 to 60 seconds; a full verse-chorus-bridge song runs 2 to 3 minutes.
Auto-generated lyrics (`lyrics_optimizer`) usually make a full song of about 3 minutes, so
for a short track write two short sections of lyrics instead.

**Pipeline**:
- Vocal: `User description -> fal-ai/minimax-music/v2.6 (lyrics_optimizer) -> MP3`
- Instrumental: `User description -> fal-ai/minimax-music/v2.6 (is_instrumental) -> MP3`
- Cover: not available through DeepSpace yet (see Cover Mode)

## Storage

All generated music is saved to `~/Music/minimax-gen/`. Create the directory if it doesn't
exist. Files are named with a timestamp and a short slug derived from the prompt:
`YYYYMMDD_HHMMSS_<slug>.mp3`

---

## Language & Interaction

Detect the user's language from their first message and respond in that language for the
entire session. This applies to all interaction text, questions, confirmations, and feedback
prompts.

**User-facing text localization rule**:
- ALL text shown to the user — including preview labels, field names, confirmations, status
  messages, playback info, feedback prompts, **and the prompt/description preview** — MUST
  be fully translated into the user's language.
- The **API prompt** sent to the model should always be written in English for best
  generation quality. However, when previewing the prompt to the user, show a localized
  description in the user's language instead of the raw English prompt. The English prompt
  is an internal implementation detail — the user does not need to see it.
- The templates below are written in English as reference. At runtime, translate every label
  and message into the user's detected language.

**Lyrics language rule**:
- Default lyrics language = the user's language. A Chinese-speaking user gets Chinese lyrics;
  an English-speaking user gets English lyrics.
- Only generate lyrics in a different language if the user **explicitly** requests it.
- When a different lyrics language is needed, embed it naturally into the vocal or genre
  description in the prompt. For example, instead of appending "with Korean lyrics", use
  "featuring a Korean female vocalist" or specify a genre that implies the language (e.g.,
  "K-pop", "J-rock", "Mandopop", "Latin pop").

---

## Workflow

### Step 0: Detect Intent

Parse the user's message to determine:

1. **Song category**: vocal (with lyrics), instrumental (no vocals), or cover
2. **Creation mode preference**: did they provide detailed requirements (Advanced) or a
   casual one-liner (Basic)?

If ambiguous, ask using this decision tree:

```
Q1: What type of music?
  - Vocal (with lyrics)
  - Instrumental (no vocals)
  - Cover

Q2: Creation mode?
  - Basic — one-line description, auto-generate
  - Advanced — edit lyrics, refine prompt, plan
```

If the user gives a clear one-liner like "make me a sad piano piece", skip the questions —
infer instrumental + basic mode and proceed.

---

### Step 1: Basic Mode

**Goal**: User provides a short description, the skill auto-generates everything, then calls
the API.

1. **Expand the description into a prompt**: Take the user's one-liner and expand it into a
   rich music prompt. Refer to the **Prompt Writing Guide** appendix at the end of this
   document for style vocabulary, genre/instrument references, and prompt structure.
   **The API prompt should always be written in English** for best generation quality,
   regardless of the user's language.
   
   Follow this pattern:
   ```
   A [mood] [BPM optional] [genre] song, featuring [vocal description],
   about [narrative/theme], [atmosphere], [key instruments and production].
   ```

2. **Show the user a preview** before generating. Translate all labels AND the prompt
   description into the user's language. The English prompt is only used internally when
   calling the API — the user should never see it. Example template (English reference —
   localize everything at runtime):

   ```
   About to generate:
   Type: Vocal / Instrumental
   Description: indie folk, melancholy, acoustic guitar, gentle female voice
   Lyrics: Auto-generated
   
   Confirm? (press enter to confirm, or tell me what to change)
   ```

3. **Call the model** (Step 3): generate the music directly.

---

### Step 2: Advanced Control Mode

**Goal**: User has full control over every parameter before generation.

1. **Lyrics phase**:
   - If user provided lyrics: display them formatted with section markers, ask for edits.
     The final lyrics will be passed as `lyrics`.
   - If user has a theme but no lyrics: will use `lyrics_optimizer` to auto-generate.
   - Support iterative editing: "change the second chorus" -> only rewrite that section.
   - User can also write lyrics themselves and pass them as `lyrics`.

2. **Prompt phase**:
   - Generate a recommended prompt based on the lyrics' mood and content.
   - Present it as editable tags the user can add/remove/modify.
   - Refer to the **Prompt Writing Guide** appendix for the full vocabulary.

3. **Advanced planning** (optional, offer but don't force):
   - Song structure: verse-chorus-verse-chorus-bridge-chorus or custom
   - BPM suggestion (encode in prompt as tempo descriptor)
   - Reference style: "something like X style" -> map to prompt tags
   - Vocal character description

4. **Final confirmation**: Show complete parameter summary, then generate.

---

### Step 3: Generate

Write the request body to a JSON file (so lyrics with line breaks stay valid JSON), start
the run, then poll for the result.

**Vocal with auto-generated lyrics** (`/tmp/song.json`):
```json
{
  "model_id": "fal-ai/minimax-music/v2.6",
  "input": {
    "prompt": "<prompt with genre, mood, vocal style, instruments, BPM>",
    "lyrics_optimizer": true
  },
  "maxCostUsd": 0.5
}
```

**Vocal with user-provided lyrics**: replace `lyrics_optimizer` with
`"lyrics": "[Verse]\nline one\nline two\n[Chorus]\n..."`.

**Instrumental (no vocal)**: replace `lyrics_optimizer` with `"is_instrumental": true`.

**Run it:**
```bash
mkdir -p ~/Music/minimax-gen
deepspace integrations invoke fal/run-model --json -y -f /tmp/song.json
# -> {"ok":true,"data":{"jobId":"<jobId>"}}

deepspace integrations invoke fal/get-result --json -y -d '{"request_id":"<jobId>"}'
# Poll every ~6 s until data.status is "COMPLETED". The song is at data.output.audio.url.
# Stop on FAILED, ERROR or CANCELLED, and give up after 10 minutes.

curl -sL -o ~/Music/minimax-gen/<filename>.mp3 "<data.output.audio.url>"
```

Put the genre, mood, vocal style, instruments, BPM, key and structure into the prompt
following the Prompt Writing Guide; the model has no separate fields for them.

Display a progress indicator while waiting. Typical generation takes 30-120 seconds. If
`fal/run-model` answers with a 429 (rate limit), wait 15-30 seconds and start it again; that
refusal means no job was created. After a timeout or "fetch failed", don't resubmit: the
first job may be running and the user would pay twice. Report the error instead. If the job
is not `COMPLETED` after 10 minutes, stop and give the user the `jobId`.

---

### Step 4: Playback

After generation, detect an available audio player and play the file.

**Detect player:**
```bash
command -v mpv || command -v ffplay || command -v afplay
```

**Play based on detected player (in priority order):**

| Player | Command | Controls |
|--------|---------|----------|
| `mpv` (preferred) | `mpv --no-video ~/Music/minimax-gen/<filename>.mp3` | space = pause/resume, q = quit, left/right = seek |
| `ffplay` | `ffplay -nodisp -autoexit ~/Music/minimax-gen/<filename>.mp3` | q = quit |
| `afplay` (macOS) | `afplay ~/Music/minimax-gen/<filename>.mp3` | Ctrl+C = stop |
| None found | Do not attempt playback | Show file path only |

After starting playback, tell the user (localize all text):

```
Now playing: <filename>.mp3
Saved to: ~/Music/minimax-gen/<filename>.mp3
```

Do NOT show playback controls (e.g. keyboard shortcuts) — they don't work in this
environment since the player runs in the background.

If no player is found (localize all text):

```
No audio player detected.
File saved to: ~/Music/minimax-gen/<filename>.mp3
Tip: Install mpv for the best playback experience (brew install mpv).
```

---

### Step 5: Feedback & Iteration

After playback, ask for feedback:

```
How was this song?
  1. Love it, keep it!
  2. Not quite, adjust and regenerate
  3. Fine-tune lyrics/style then regenerate
  4. Don't want it, start over
```

Based on feedback:
- **Satisfied**: Done. Mention the file path again.
- **Adjust & regenerate**: Ask what to change (prompt? lyrics? style?), apply edits,
  re-run generation. Keep the old file with a `_v1` suffix for comparison.
- **Fine-tune**: Enter Advanced Control Mode with the current parameters pre-filled.
- **Delete & restart**: Remove the file, go back to Step 0.

---

## Cover Mode

Not available through DeepSpace yet. MiniMax's cover model (`music-cover`) is not on fal,
and the fal song-remix models are not runnable through DeepSpace at the time of writing. If
the user asks for a cover, explain this, and offer instead an original song in the target
style, with original lyrics inspired by the source's theme (never the copyrighted lyrics).

## Error Handling

| Error | Action |
|-------|--------|
| `deepspace` not found | `npm install -g deepspace`, then `deepspace auth login` |
| Not signed in / 401 | `deepspace auth login` |
| `insufficient_credits` | Tell the user to add credits to their DeepSpace account |
| 429 rate limit from fal | Wait 15-30 seconds and start the run again |
| `data.status` is `FAILED`, `ERROR` or `CANCELLED` | Final: stop polling and show the error; if it mentions content safety, adjust the prompt or lyrics |
| Timeout or "fetch failed" on submit | Don't resubmit blindly; the first job may be running. Report it |
| Invalid lyrics format | Auto-fix section markers, warn user |
| No audio player found | Save file and tell user the path, suggest installing mpv |
| Network error | Show error detail, suggest checking connection |

## Important Notes

- **Never reproduce copyrighted lyrics.** When doing covers, always write original lyrics
  inspired by the song's theme. Explain this to the user.
- **Prompt language**: The API prompt works best with English tags. Chinese tags are also
  acceptable. Mixing is OK.
- **Section markers in lyrics**: The model recognizes `[Intro]`, `[Verse]`, `[Pre Chorus]`,
  `[Chorus]`, `[Post Chorus]`, `[Hook]`, `[Bridge]`, `[Interlude]`, `[Transition]`,
  `[Build Up]`, `[Break]`, `[Inst]`, `[Solo]` and `[Outro]`. Always include them when providing `lyrics`.
- **File management**: If `~/Music/minimax-gen/` has more than 50 files, suggest cleanup
  when starting a new session.
- **Structured params**: The model takes one `prompt`, so write genre, mood, vocals,
  instruments and BPM into it as one vivid description (see the Prompt Writing Guide).
- **Lyrics language via style**: When the user wants lyrics in a specific language, express
  it through the vocal description or genre (e.g., "Japanese female vocalist", "Mandopop
  ballad") rather than appending a language directive to the prompt.

---

## Appendix: Prompt Writing Guide

See [references/prompt_guide.md](references/prompt_guide.md) for the complete prompt writing guide,
including genre/vocal/instrument references and BPM tables.
