# Voice every script line with ElevenLabs through DeepSpace. Word timings come from ElevenLabs' own character
# alignment, so no ASR backend, venv or model download is needed.
#   usage: python3 deepspace_voice.py VOICE.json NARRATION_DIR
#     VOICE.json "elevenlabs": {"voice_id", "model_id", "voice_settings"} (see voice.example.json; all optional)
#     NARRATION_DIR holds script.json and build_timing.py (new_episode.sh copies it there)
#   writes voice/final_<ROLE>/<id>.wav (trimmed to the speech, -16 LUFS, 48 kHz mono), voice/chosen_<ROLE>.json,
#          voice/asr_<ROLE>_final.json (the asr.py format) and timing_<ROLE>.js
#   env: ONLY=l1_hook,l3_name (re-voice some lines; the others keep their files), ROLE=narrator, SCRIPT=script.json
#   A line's "tts" field is spoken instead of its "text" (pronunciation); captions keep "text".
#   Needs ffmpeg and the DeepSpace CLI logged in. Billed per character (about $0.03 for a 90-word script on eleven_v4_turbo).
import base64, json, os, subprocess, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "tools"))
from deepspace import call_paid  # noqa: E402

if len(sys.argv) < 3:
    sys.exit("usage: deepspace_voice.py VOICE.json NARRATION_DIR")
voice = json.load(open(sys.argv[1])).get("elevenlabs", {})
os.chdir(sys.argv[2])
role, script = os.environ.get("ROLE", "narrator"), json.load(open(os.environ.get("SCRIPT", "script.json")))
only = set(filter(None, os.environ.get("ONLY", "").split(",")))
final_dir = f"voice/final_{role}"
os.makedirs(final_dir, exist_ok=True)
asr_path, chosen_path = f"voice/asr_{role}_final.json", f"voice/chosen_{role}.json"
asr = json.load(open(asr_path)) if os.path.exists(asr_path) else {}
chosen = json.load(open(chosen_path)) if os.path.exists(chosen_path) else {}
tmp, chars = tempfile.mkdtemp(), 0

for ln in script:
    lid = ln["id"]
    if only and lid not in only:
        continue
    say = ln.get("tts", ln["text"])
    body = {"text": say, "voice_id": voice.get("voice_id", "6WwXjDDEMyNmFG95zycZ"),
            "model_id": voice.get("model_id", "eleven_v4_turbo"), "output_format": "mp3_44100_128"}
    if voice.get("voice_settings"):
        body["voice_settings"] = voice["voice_settings"]
    d = call_paid("elevenlabs/generate-speech-with-timestamps", body)["data"]
    chars += len(say)
    if d.get("warning"):
        print(f"{lid}: {d['warning']}", file=sys.stderr)
    raw = os.path.join(tmp, f"{lid}.mp3")
    open(raw, "wb").write(base64.b64decode(d["audioUrl"].split(",", 1)[1]))
    al = d.get("alignment") or d.get("normalized_alignment")
    if not al:
        sys.exit(f"{lid}: ElevenLabs returned no alignment; rerun with ONLY={lid}")
    # characters -> words, timed by their letters and digits only (a trailing comma's span is the pause after it)
    words, cur = [], None
    for c, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if c.isspace():
            cur = None
            continue
        if cur is None:
            cur = {"w": "", "s": None, "e": s}; words.append(cur)
        cur["w"] += c
        if c.isalnum():
            cur["s"] = s if cur["s"] is None else cur["s"]; cur["e"] = e
    words = [dict(w, s=w["e"] if w["s"] is None else w["s"]) for w in words]
    # cut to the speech (50 ms lead-in, 150 ms tail) so build_vo.py's gaps are the only pauses between lines
    t0 = max(0.0, words[0]["s"] - 0.05); t1 = words[-1]["e"] + 0.15
    dst = f"{final_dir}/{lid}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-ss", f"{t0:.3f}", "-to", f"{t1:.3f}",
                    "-af", "highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000", "-ac", "1", dst], check=True)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", dst],
                               capture_output=True, text=True, check=True).stdout)
    asr[dst] = {"text": say, "dur": round(dur, 3),
                "words": [{"w": w["w"], "s": round(w["s"] - t0, 3), "e": round(w["e"] - t0, 3)} for w in words]}
    chosen[lid] = dst
    json.dump(asr, open(asr_path, "w"), indent=1)          # saved per line, so a later failure keeps the paid lines
    json.dump(chosen, open(chosen_path, "w"), indent=1)
    print(f"{lid}: {dur:.2f} s, {len(words)} words", file=sys.stderr)

print(f"voiced {chars} characters (about ${chars * 0.000052:.4f} on eleven_v4_turbo at the paid-tier rate)", file=sys.stderr)
if os.path.exists("build_timing.py"):
    env = dict(os.environ, CHOSEN=chosen_path, TIMING_OUT=f"timing_{role}.js")
    subprocess.run([sys.executable, "build_timing.py", asr_path], env=env, check=True)
