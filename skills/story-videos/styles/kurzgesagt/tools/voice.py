# Narration with word timestamps from ElevenLabs, through DeepSpace (elevenlabs/generate-speech-with-timestamps).
# usage: python voice.py FILM_DIR script.txt [voice_id]
# writes FILM_DIR/audio/voice.mp3 and FILM_DIR/audio/words.json ([[word, start, end], ...], seconds)
# Needs the DeepSpace CLI, logged in (deepspace auth whoami). Billed per character to the DeepSpace account.
# Never change the speed of the result (no atempo). The film's length follows the voice.
import base64, json, os, sys
from deepspace import call

film, script = sys.argv[1], open(sys.argv[2]).read().strip()
voice_id = sys.argv[3] if len(sys.argv) > 3 else 'UGTtbzgh3HObxRjWaSpr'   # ElevenLabs premade "Brian - gentle realistic reader"
d = call('elevenlabs/generate-speech-with-timestamps',
         {'text': script, 'voice_id': voice_id, 'model_id': 'eleven_multilingual_v2', 'output_format': 'mp3_44100_192',
          'voice_settings': {'stability': .5, 'similarity_boost': .75, 'style': 0.0, 'use_speaker_boost': True}})
os.makedirs(f'{film}/audio', exist_ok=True)
open(f'{film}/audio/voice.mp3', 'wb').write(base64.b64decode(d['audioUrl'].split(',', 1)[1]))
a = d['alignment']; words, cur = [], ''
for ch, s, e in zip(a['characters'], a['character_start_times_seconds'], a['character_end_times_seconds']):
    if ch.isspace():
        if cur: words.append([cur, s0, pe]); cur = ''
        continue
    if not cur: s0 = s
    cur += ch; pe = e
if cur: words.append([cur, s0, pe])
json.dump(words, open(f'{film}/audio/words.json', 'w'))
print(len(script), 'characters, duration', round(a['character_end_times_seconds'][-1], 2), 's')
print(' '.join(f'{w}@{s:.2f}' for w, s, e in words))
