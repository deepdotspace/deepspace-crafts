#!/usr/bin/env python3
"""Optional cloud narration: ElevenLabs through DeepSpace (`elevenlabs/generate-speech-with-timestamps`), billed to the
user's DeepSpace account; no ElevenLabs key.

One request per semantic chunk. ElevenLabs returns per-character timings, grouped here into words, so captions are timed
by the voice itself even without a local recognizer (the other cloud voices fall back to the pause split). Job options:
"elevenlabs": {"voice_id": "...", "model_id": "eleven_v4_turbo", "stability": 0.5}; list voices with
`deepspace integrations invoke elevenlabs/list-voices --json -y`.
"""
import argparse
import json
from pathlib import Path
import tempfile
import deepspace
from narration_master import build_master, SAMPLE_RATE

MODEL = 'eleven_v4_turbo'


def request_body(text, options):
    body = {'text': text, 'model_id': options.get('model_id', MODEL), 'output_format': 'mp3_44100_128'}
    if options.get('voice_id'):
        body['voice_id'] = options['voice_id']
    if options.get('stability') is not None:
        body['voice_settings'] = {'stability': float(options['stability'])}
    return body


def words_from(alignment):
    """Per-character timings -> [{'text', 'start', 'end'}] per word (spaces split words; CJK characters stay single).
    No alignment -> no words: captions then fall back to local ASR or the pause split."""
    words, current = [], None
    if not alignment:
        return words
    for char, start, end in zip(alignment['characters'], alignment['character_start_times_seconds'], alignment['character_end_times_seconds']):
        if char.isspace():
            current = None
            continue
        if current is None or not char.isascii() or not current['text'][-1].isascii():
            current = {'text': '', 'start': start, 'end': end}
            words.append(current)
        current['text'] += char
        current['end'] = end
    return words


def synthesizer(options):
    from audio_gate import decode

    def synthesize(text, seed):  # no seed parameter; a retry is a new request
        data = deepspace.invoke('elevenlabs/generate-speech-with-timestamps', request_body(text, options))
        with tempfile.NamedTemporaryFile(suffix='.mp3') as handle:
            deepspace.save(data['audioUrl'], handle.name)
            return decode(handle.name), SAMPLE_RATE, words_from(data.get('alignment') or data.get('normalized_alignment'))
    return synthesize


def generate(job):
    root = Path(job).resolve()
    manifest = json.loads((root/'job.json').read_text())
    options = manifest.get('elevenlabs', {})
    identity = {'engine': 'elevenlabs-deepspace', 'model_id': options.get('model_id', MODEL), 'voice_id': options.get('voice_id'),
                'stability': options.get('stability')}
    target, alignment = build_master(root, manifest, synthesizer(options), identity, options)
    print('READY', target, alignment, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('job', type=Path)
    generate(parser.parse_args().job)
