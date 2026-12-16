#!/usr/bin/env python3
"""Optional cloud narration: ByteDance Seed Speech (Doubao TTS) through DeepSpace, billed to the user's DeepSpace
account; no Volcengine keys. Runs fal's `fal-ai/bytedance/seed-speech/tts/v2` via `deepspace integrations invoke fal/run-model`.

One request per semantic chunk. Speakers are fal's Seed Speech voices (e.g. felix_zh, celeste_zh, cedric_en_zh, sophie_en_zh,
tim_en; `fal/get-model` lists them all); `voice_instruction` steers the delivery. This route returns no word timestamps, so
captions come from local ASR or the pause split, as with Gemini TTS.
"""
import argparse
import json
from pathlib import Path
import tempfile
import deepspace
from narration_master import build_master, SAMPLE_RATE

MODEL = 'fal-ai/bytedance/seed-speech/tts/v2'
SPEAKER = 'felix_zh'
HOLD_USD = .5  # most a chunk may cost ($0.03 per 1000 characters); charged the actual cost


def request_body(text, options):
    body = {'text': text, 'voice': options.get('speaker', SPEAKER), 'output_format': 'mp3', 'sample_rate': SAMPLE_RATE,
            'speed': float(options.get('speed', 1))}
    for key in ('voice_instruction', 'language'):
        if options.get(key):
            body[key] = options[key]
    return body


def synthesizer(options):
    from audio_gate import decode

    def synthesize(text, seed):  # the service takes no seed; a retry is simply a new request
        data = deepspace.fal(MODEL, request_body(text, options), HOLD_USD)
        with tempfile.NamedTemporaryFile(suffix='.mp3') as handle:
            deepspace.save(deepspace.output_of(data)['audio']['url'], handle.name)
            return decode(handle.name), SAMPLE_RATE
    return synthesize


def generate(job):
    root = Path(job).resolve()
    manifest = json.loads((root/'job.json').read_text())
    options = manifest.get('volcengine', {})
    identity = {'engine': 'seed-speech-deepspace', 'model': MODEL, 'speaker': options.get('speaker', SPEAKER),
                'speed': float(options.get('speed', 1)), 'voice_instruction': options.get('voice_instruction')}
    target, alignment = build_master(root, manifest, synthesizer(options), identity, options)
    print('READY', target, alignment, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('job', type=Path)
    generate(parser.parse_args().job)
