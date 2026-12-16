#!/usr/bin/env python3
"""
Audio stage: per-beat narration (one consistent voice) + one instrumental BGM.

Narration uses ElevenLabs (elevenlabs/tts/eleven-v4-turbo on fal: a named `voice`
+ `language_code`), so every beat is spoken in the same voice — this sidesteps
Omni's clip-to-clip voice drift.

VOICE CLONING: set `voice.clone_ref` to a local audio sample (10 s or more). The
sample is cloned ONCE with fal-ai/minimax/voice-clone ($1.50), the resulting
`custom_voice_id` is saved in beats.json as `voice.clone_voice_id`, and every beat
is then voiced with MiniMax Speech 02 HD in that voice ($0.10 per 1k characters).
Per-beat generation keeps beat alignment robust.

Usage: python3 audio.py <project_dir>   (default: out/tang-30s)
"""
import json
import os
import subprocess
import sys

import deepspace
from provider import get_provider, run_jobs

# ElevenLabs is a clean, predictable multilingual TTS (named voices + language
# select) — the default. MiniMax voice-clone handles narration in a real person's voice.
VOICE_MODEL = "elevenlabs/tts/eleven-v4-turbo"
CLONE_MODEL = "fal-ai/minimax/voice-clone"        # one-time, $1.50 per clone
CLONE_TTS_MODEL = "fal-ai/minimax/speech-02-hd"    # speaks with the cloned voice id
MUSIC_MODEL = "fal-ai/minimax-music/v2.6"


def probe_dur(path: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    try:
        return float(out.strip())
    except ValueError:
        return 0.0


def run(project_dir: str):
    bpath = os.path.join(project_dir, "beats.json")
    with open(bpath) as f:
        doc = json.load(f)
    adir = os.path.join(project_dir, "audio")
    os.makedirs(adir, exist_ok=True)

    prov = get_provider(doc.get("provider"))
    voice = doc.get("voice", {})
    voice_name = voice.get("voice", "Brian")    # ElevenLabs voice name; see references/voices.md
    language = voice.get("language", doc.get("language", "en"))

    clone_ref = voice.get("clone_ref")          # local audio sample -> clone this voice
    if clone_ref and not (voice.get("clone_voice_id") and voice.get("clone_voice_src") == clone_ref):
        print(f"[clone] cloning {clone_ref} once ({CLONE_MODEL}, $1.50)")
        out = deepspace.run(CLONE_MODEL, {"audio_url": prov.upload(clone_ref),
                                          "noise_reduction": True}, hold_usd=2)["raw"]
        voice.update(clone_voice_id=out["custom_voice_id"], clone_voice_src=clone_ref)
        doc["voice"] = voice
        with open(bpath, "w") as f:             # save now: a re-run must not pay to clone again
            json.dump(doc, f, ensure_ascii=False, indent=2)

    specs = {}
    for beat in doc["beats"]:
        if clone_ref:
            specs[f"narr_{beat['id']}"] = (lambda t=beat["narration"]: prov.submit_audio(
                CLONE_TTS_MODEL, text=t, voice_setting={"voice_id": voice["clone_voice_id"]},
                output_format="url"))
        else:
            specs[f"narr_{beat['id']}"] = (lambda t=beat["narration"]: prov.submit_audio(
                VOICE_MODEL, text=t, voice=voice_name, language_code=language,
                output_format="mp3_44100_128"))

    # BGM: only generate if we don't already have one (it's slow + costs more).
    bgm_path = os.path.join(adir, "bgm.mp3")
    if not os.path.exists(bgm_path):
        music_prompt = doc.get("music", "cinematic majestic traditional Chinese guzheng erhu, warm")
        specs["bgm"] = (lambda mp=music_prompt: prov.submit_audio(
            MUSIC_MODEL, prompt=mp, is_instrumental=True))
    else:
        print(f"[bgm] reuse existing {bgm_path}")

    done = run_jobs(prov, specs, poll_s=4, max_retries=2, deadline_s=600)

    # download + record
    for beat in doc["beats"]:
        url = done.get(f"narr_{beat['id']}")
        if url:
            dest = os.path.join(adir, f"narr_{beat['id']}.mp3")
            prov.download(url, dest)
            beat["narration_audio"] = dest
            beat["narration_dur"] = round(probe_dur(dest), 2)
            print(f"[narr {beat['id']}] {beat['narration_dur']}s -> {dest}")
    bgm_url = done.get("bgm")
    if bgm_url:
        bgm = os.path.join(adir, "bgm.mp3")
        prov.download(bgm_url, bgm)
        doc["bgm_path"] = bgm
        doc["bgm_dur"] = round(probe_dur(bgm), 2)
        print(f"[bgm] {doc['bgm_dur']}s -> {bgm}")

    with open(bpath, "w") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    print("updated", bpath)


if __name__ == "__main__":
    proj = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(__file__), "..", "out", "tang-30s")
    run(os.path.abspath(proj))
