"""Transcribe a video with ElevenLabs Scribe v2, run through DeepSpace.

Extracts mono 16kHz audio via ffmpeg, sends it to Scribe (on fal, via
`deepspace integrations invoke fal/run-model`) with verbatim + diarize +
audio events + word-level timestamps, writes the full response to
<edit_dir>/transcripts/<video_stem>.json. Needs a logged-in DeepSpace CLI
(`npm install -g deepspace && deepspace auth login`), no provider key.

Cached: if the output file already exists, the upload is skipped.

Usage:
    python helpers/transcribe.py <video_path>
    python helpers/transcribe.py <video_path> --edit-dir /custom/edit
    python helpers/transcribe.py <video_path> --language en
"""

from __future__ import annotations

import argparse
import array
import json
import math
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import base64


SCRIBE_MODEL = "fal-ai/elevenlabs/speech-to-text/scribe-v2"
# Audio goes inline as a data URL, so long takes are sent in pieces small enough for one request.
CHUNK_SECONDS = 600
# One piece of up to 10 minutes normally transcribes in well under a minute.
POLL_LIMIT_SECONDS = 15 * 60


def deepspace(target: str, body: dict) -> dict:
    """One `deepspace integrations invoke` call; returns the parsed JSON reply."""
    r = subprocess.run(
        ["deepspace", "integrations", "invoke", target, "--json", "-y", "-f", "-"],
        input=json.dumps(body), capture_output=True, text=True,
    )
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"{target} failed: {(r.stdout + r.stderr)[-500:]}")


def check_deepspace() -> None:
    try:
        ok = subprocess.run(["deepspace", "auth", "whoami"], capture_output=True).returncode == 0
    except FileNotFoundError:
        ok = False
    if not ok:
        sys.exit("DeepSpace CLI not logged in. Run: npm install -g deepspace && deepspace auth login")


def count_audio_tracks(video_path: Path) -> int:
    """How many audio streams the container holds."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a",
         "-show_entries", "stream=index", "-of", "csv=p=0", str(video_path)],
        capture_output=True, text=True,
    )
    return len([ln for ln in out.stdout.splitlines() if ln.strip()])


def peak_dbfs(wav_path: Path) -> float:
    """Peak level of a 16-bit PCM wav, in dBFS. -inf for digital silence."""
    peak = 0
    with wave.open(str(wav_path), "rb") as w:
        # A chunk at a time: batch mode runs several of these at once, and a two-hour
        # take is 230 MB of 16 kHz mono before the array copy doubles it.
        while frames := w.readframes(1 << 16):
            samples = array.array("h", frames)
            peak = max(peak, max(samples), -min(samples))
    return 20 * math.log10(peak / 32768) if peak > 0 else float("-inf")


def extract_audio(video_path: Path, dest: Path, audio_track: int = 0) -> None:
    cmd = [
        "ffmpeg", "-y", "-i", str(video_path),
        "-map", f"0:a:{audio_track}",
        "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
        str(dest),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def call_scribe(audio_path: Path, language: str | None = None) -> dict:
    """Scribe one audio file (any length) through DeepSpace. Returns Scribe's JSON:
    {text, language_code, words: [{text, type, start, end, speaker_id}]}."""
    duration = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(audio_path)],
        capture_output=True, text=True, check=True).stdout)
    merged: dict = {"text": "", "words": []}
    with tempfile.TemporaryDirectory() as tmp:
        offset = 0.0
        while offset < duration:
            piece = Path(tmp) / f"{int(offset)}.mp3"
            subprocess.run(
                ["ffmpeg", "-y", "-ss", str(offset), "-t", str(CHUNK_SECONDS), "-i", str(audio_path),
                 "-ac", "1", "-c:a", "libmp3lame", "-b:a", "48k", str(piece)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            part = scribe_piece(piece, language)
            for w in part.get("words", []):
                for k in ("start", "end"):
                    if w.get(k) is not None:
                        w[k] = round(w[k] + offset, 3)
                merged["words"].append(w)
            merged["text"] = (merged["text"] + " " + part.get("text", "")).strip()
            for k in ("language_code", "language_probability"):
                merged.setdefault(k, part.get(k))
            offset += CHUNK_SECONDS
    return merged


def scribe_piece(mp3: Path, language: str | None) -> dict:
    inp = {
        "audio_url": "data:audio/mpeg;base64," + base64.b64encode(mp3.read_bytes()).decode(),
        "diarize": True,
        "tag_audio_events": True,
    }
    if language:
        inp["language_code"] = language
    # maxCostUsd is a hold for per-minute models; the run is charged at its real cost (under a cent a minute).
    body = {"model_id": SCRIBE_MODEL, "input": inp, "maxCostUsd": 2}
    for attempt in range(20):
        job = deepspace("fal/run-model", body)
        if (job.get("data") or {}).get("jobId"):
            break
        if not rate_limited(job):  # only a clear refusal is resubmitted; anything else may already be billed
            raise RuntimeError(f"Scribe submit failed: {json.dumps(job)[:500]}")
        time.sleep(10 + 5 * attempt)
    else:
        raise RuntimeError("Scribe submit kept hitting fal's rate limit")
    job_id = job["data"]["jobId"]
    deadline, errors = time.time() + POLL_LIMIT_SECONDS, 0
    while time.time() < deadline:
        time.sleep(5)
        try:
            r = deepspace("fal/get-result", {"request_id": job_id})
        except RuntimeError:  # a dropped status check; the job itself keeps running
            r = {"ok": False, "error": "status check failed"}
        d = r.get("data") or {}
        status = str(d.get("status", "")).upper()
        if status == "COMPLETED":
            return d.get("output") or d.get("result") or {}
        if status in ("FAILED", "ERROR", "CANCELLED"):
            raise RuntimeError(f"Scribe failed: {json.dumps(r)[:500]}")
        errors = errors + 1 if r.get("ok") is False and not rate_limited(r) else 0
        if errors >= 5:
            raise RuntimeError(f"Scribe status checks keep failing for job {job_id}: {json.dumps(r)[:500]}")
    raise RuntimeError(f"Scribe job {job_id} still not done after {POLL_LIMIT_SECONDS // 60} minutes; "
                       f"check it later with: deepspace integrations invoke fal/get-result --json -y -d '{{\"request_id\":\"{job_id}\"}}'")


def rate_limited(reply: dict) -> bool:
    """True when the platform refused the call for rate limiting (nothing was charged)."""
    err = str(reply.get("error", "")).lower()
    return reply.get("ok") is False and ("429" in err or "rate limit" in err)


def transcript_path(edit_dir: Path, video: Path, audio_track: int = 0) -> Path:
    """Where a video's transcript lands.

    The track belongs in the name, or a rerun with --audio-track hands back the transcript of
    the track it is meant to replace. Track 0 keeps the plain name, so transcripts made before
    the flag existed stay valid. Batch mode tests its cache with this too — one function, so
    the two cannot drift apart.
    """
    suffix = "" if audio_track == 0 else f".track{audio_track}"
    return edit_dir / "transcripts" / f"{video.stem}{suffix}.json"


def transcribe_one(
    video: Path,
    edit_dir: Path,
    language: str | None = None,
    verbose: bool = True,
    audio_track: int = 0,
) -> Path:
    """Transcribe a single video. Returns path to transcript JSON.

    Cached: returns existing path immediately if the transcript already exists.
    """
    transcripts_dir = edit_dir / "transcripts"
    transcripts_dir.mkdir(parents=True, exist_ok=True)
    out_path = transcript_path(edit_dir, video, audio_track)

    if out_path.exists():
        if verbose:
            print(f"cached: {out_path.name}")
        return out_path

    if verbose:
        print(f"  extracting audio from {video.name}", flush=True)

    n_tracks = count_audio_tracks(video)
    if n_tracks > 1 and verbose:
        print(f"  note: {video.name} has {n_tracks} audio tracks, using track "
              f"{audio_track + 1} (--audio-track to change)", flush=True)

    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp) / f"{video.stem}.wav"
        extract_audio(video, audio, audio_track)

        # Uploading silence costs the same as uploading speech and returns
        # nothing, so catch the wrong-track case before paying for it.
        peak = peak_dbfs(audio)
        if peak < -60.0:
            raise RuntimeError(
                f"track {audio_track + 1} of {video.name} is silent "
                f"(peak {peak:.1f} dBFS) - not uploading. "
                + (f"The file has {n_tracks} audio tracks; try --audio-track "
                   + " or ".join(str(i) for i in range(n_tracks) if i != audio_track) + "."
                   if n_tracks > 1 else "Check the source audio.")
            )

        size_mb = audio.stat().st_size / (1024 * 1024)
        if verbose:
            print(f"  uploading {video.stem}.wav ({size_mb:.1f} MB)", flush=True)
        payload = call_scribe(audio, language)

    out_path.write_text(json.dumps(payload, indent=2))
    dt = time.time() - t0

    if verbose:
        kb = out_path.stat().st_size / 1024
        print(f"  saved: {out_path.name} ({kb:.1f} KB) in {dt:.1f}s")
        if isinstance(payload, dict) and "words" in payload:
            print(f"    words: {len(payload['words'])}")

    return out_path


def main() -> None:
    ap = argparse.ArgumentParser(description="Transcribe a video with ElevenLabs Scribe (via DeepSpace)")
    ap.add_argument("video", type=Path, help="Path to video file")
    ap.add_argument(
        "--edit-dir",
        type=Path,
        default=None,
        help="Edit output directory (default: <video_parent>/edit)",
    )
    ap.add_argument(
        "--language",
        type=str,
        default=None,
        help="Optional ISO language code (e.g., 'en'). Omit to auto-detect.",
    )
    ap.add_argument(
        "--audio-track",
        type=int,
        default=0,
        help="Zero-based audio track to transcribe. OBS writes the game on track 0 "
             "and the mic on track 1; without this ffmpeg applies its default audio "
             "stream selection, which picks the track with the most channels.",
    )
    args = ap.parse_args()

    video = args.video.resolve()
    if not video.exists():
        sys.exit(f"video not found: {video}")

    edit_dir = (args.edit_dir or (video.parent / "edit")).resolve()
    check_deepspace()

    transcribe_one(
        video=video,
        edit_dir=edit_dir,
        language=args.language,
        audio_track=args.audio_track,
    )


if __name__ == "__main__":
    main()
