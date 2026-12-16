#!/usr/bin/env python3
"""Optional cloud narration: Gemini TTS through DeepSpace (`speech/text-to-speech`), billed to the user's DeepSpace
account; no GEMINI_API_KEY. Voices: https://aistudio.google.com/docs/speech-generation .

One request per semantic chunk, raw 16-bit PCM (24 kHz mono) converted locally; Gemini returns no timestamps, so
captions come from local ASR or the pause split. `style` becomes the call's speaking instructions.
"""
import argparse
import base64
import json
from pathlib import Path
import numpy as np
import deepspace
from narration_master import build_master

MODEL = 'gemini-3.8-flash-tts'
VOICE = 'Iapetus'
RATE = 24000


def request_body(text, options):
    body = {'input': text, 'model': options.get('model', MODEL), 'voice': options.get('voice', VOICE), 'response_format': 'pcm'}
    if options.get('style'):
        body['instructions'] = options['style']
    return body


def audio_from(data):
    audio = data.get('audioUrl') or ''
    if ',' not in audio:
        raise RuntimeError('Gemini TTS returned no audio')
    return np.frombuffer(base64.b64decode(audio.split(',', 1)[1]), dtype='<i2').astype(np.float64) / 32768


def synthesizer(options):
    def synthesize(text, seed):  # no seed parameter; a retry is a new request
        return audio_from(deepspace.invoke('speech/text-to-speech', request_body(text, options))), RATE
    return synthesize


def generate(job):
    root = Path(job).resolve()
    manifest = json.loads((root/'job.json').read_text())
    options = manifest.get('gemini_tts', {})
    identity = {'engine': 'gemini-deepspace', 'model': options.get('model', MODEL), 'voice': options.get('voice', VOICE), 'style': options.get('style')}
    target, alignment = build_master(root, manifest, synthesizer(options), identity, options)
    print('READY', target, alignment, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('job', type=Path)
    generate(parser.parse_args().job)
