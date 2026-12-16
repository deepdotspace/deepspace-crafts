# One ElevenLabs sound effect through DeepSpace (fal-ai/elevenlabs/sound-effects/v2):
#   python sfx.py FILM_DIR name seconds "prompt"  ->  FILM_DIR/audio/sfx/name.mp3
# End every prompt with "no music". Prints the cost DeepSpace charged (fal bills ~$0.002 per second of audio).
import os, sys
from deepspace import fal, download

film, name, dur, text = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
os.makedirs(f'{film}/audio/sfx', exist_ok=True)
d = fal('fal-ai/elevenlabs/sound-effects/v2',
        {'text': text, 'duration_seconds': dur, 'prompt_influence': 0.5, 'output_format': 'mp3_44100_192'}, 2)   # a $2 hold; DeepSpace charges fal's actual cost
download(d['output']['audio']['url'], f'{film}/audio/sfx/{name}.mp3')
print(name, 'cost usd:', d.get('costUsd'))
