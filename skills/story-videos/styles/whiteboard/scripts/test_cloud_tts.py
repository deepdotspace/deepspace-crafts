"""Optional cloud adapters (through DeepSpace) with the CLI call mocked; no request ever leaves the machine."""
import base64
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import numpy as np
import elevenlabs_tts
import gemini_tts
import volcengine_tts
from test_audio_gate import speech_like, save


class CloudTTSTests(unittest.TestCase):
    def test_seed_speech_request_goes_through_deepspace(self):
        body = volcengine_tts.request_body('你好。', {'speaker': 'celeste_zh', 'voice_instruction': '沉稳的纪录片旁白'})
        self.assertEqual(body, {'text': '你好。', 'voice': 'celeste_zh', 'output_format': 'mp3', 'sample_rate': 48000, 'speed': 1.0,
                                'voice_instruction': '沉稳的纪录片旁白'})
        with tempfile.TemporaryDirectory() as directory:
            wav = save(Path(directory) / 'speech.wav', speech_like([(1.5, .3)]))
            mp3 = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(wav), '-f', 'mp3', '-'], capture_output=True, check=True).stdout
        reply = {'status': 'COMPLETED', 'output': {'audio': {'url': 'data:audio/mpeg;base64,' + base64.b64encode(mp3).decode()}}}
        with patch('deepspace.fal', return_value=reply) as fal:
            samples, rate = volcengine_tts.synthesizer({})('你好。', 1)
        self.assertEqual(fal.call_args.args[0], 'fal-ai/bytedance/seed-speech/tts/v2')
        self.assertEqual(rate, 48000)
        self.assertAlmostEqual(len(samples) / rate, 1.8, delta=.1)

    def test_elevenlabs_character_times_become_words(self):
        alignment = {'characters': list('Hi there. 你好'), 'character_start_times_seconds': [k * .1 for k in range(12)],
                     'character_end_times_seconds': [k * .1 + .1 for k in range(12)]}
        words = elevenlabs_tts.words_from(alignment)
        self.assertEqual([word['text'] for word in words], ['Hi', 'there.', '你', '好'])
        self.assertEqual((round(words[1]['start'], 2), round(words[1]['end'], 2)), (.3, .9))
        self.assertEqual(elevenlabs_tts.request_body('Hi.', {'voice_id': 'v1'})['voice_id'], 'v1')
        self.assertEqual(elevenlabs_tts.words_from(None), [], 'no alignment: captions fall back to ASR or pauses')

    def test_fal_polling_stops_at_the_deadline_with_the_job_id(self):
        import deepspace
        replies = iter([{'jobId': 'job-7'}] + [{'status': 'IN_PROGRESS'}] * 5)
        with patch('deepspace.invoke', side_effect=lambda *a, **k: next(replies)), patch('deepspace.POLL_SECONDS', 0):
            with self.assertRaisesRegex(RuntimeError, 'job-7'):
                deepspace.fal('m', {}, 1, deadline=0)
        self.assertEqual(deepspace.cost_of({'costUsd': .12, 'output': 'not a dict'}), .12)

    def test_gemini_request_and_pcm_response(self):
        body = gemini_tts.request_body('你好。', {'style': '沉稳的纪录片旁白'})
        self.assertEqual(body, {'input': '你好。', 'model': 'gemini-3.8-flash-tts', 'voice': 'Iapetus', 'response_format': 'pcm',
                                'instructions': '沉稳的纪录片旁白'})
        pcm = (np.sin(np.arange(2400) / 10) * 8000).astype('<i2').tobytes()
        reply = {'audioUrl': 'data:audio/pcm;base64,' + base64.b64encode(pcm).decode()}
        with patch('deepspace.invoke', return_value=reply) as invoke:
            samples, rate = gemini_tts.synthesizer({})('你好。', 1)
        self.assertEqual(invoke.call_args.args[0], 'speech/text-to-speech')
        self.assertEqual((len(samples), rate), (2400, 24000))

    def test_voice_studio_sends_sampling_fields_per_chunk_and_reads_transcripts(self):
        from voice_studio import studio_synthesizer, studio_transcriber, SAMPLING
        with tempfile.TemporaryDirectory() as directory:
            wav = save(Path(directory) / 'speech.wav', speech_like([(1., .3)]))
            response = MagicMock(status_code=200, headers={'Content-Type': 'audio/wav'}, content=wav.read_bytes())
            with patch('requests.post', return_value=response) as post:
                samples, rate = studio_synthesizer('http://127.0.0.1:3900', {'ref_text': '参考。', 'max_chunk_chars': '0', **SAMPLING}, wav)('一段。', 7)
            fields = post.call_args.kwargs['data']
            self.assertEqual((fields['text'], fields['seed'], fields['temperature'], fields['top_k'], fields['max_chunk_chars']), ('一段。', '7', '0.9', '50', '0'))
            self.assertEqual((len(samples), rate), (len(speech_like([(1., .3)])), 48000))
            response = MagicMock(status_code=200)
            response.json.return_value = {'text': '你好世界', 'segments': [{'start': 0., 'end': 1., 'text': '你好世界',
                                          'words': [{'word': '你好', 'start': 0., 'end': .4}, {'word': '世界', 'start': .5, 'end': 1.}]}]}
            with patch('requests.post', return_value=response):
                words = studio_transcriber('http://127.0.0.1:3900', 'zh')(wav)
            self.assertEqual([word['text'] for word in words['words']], ['你好', '世界'])

    def test_mix_normalizes_linearly_without_changing_duration(self):
        from video_renderer import mix_audio
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'work').mkdir()
            save(root / 'work/narration.wav', .3 * speech_like([(2.5, .5)] * 4) + .01)
            mix_audio(root, {'duration': 12.})
            report = json.loads((root / 'work/audio-mix-report.json').read_text())
            self.assertEqual(report['loudnorm_mode'], 'linear')
            self.assertIn('highpass=f=70', report['narration_filter'])
            from audio_gate import decode, measure
            mixed = decode(root / 'work/mix.wav')
            self.assertEqual(len(mixed), len(decode(root / 'work/narration.wav')))
            self.assertLess(abs(measure(mixed)['dc_offset']), .001)


if __name__ == '__main__':
    unittest.main()
