#!/usr/bin/env node
// Generate an SFX kit with ElevenLabs Sound Effects v3 through DeepSpace. PAID calls: confirm with the user first.
//
// Usage: node sfx.mjs kit.json assets/audio/sfx
//   kit.json: { "dot_pop": ["tiny rubbery bouncy ball pop, clean digital", 0.5], ... }
//   Durations must be 0.5-30 seconds. Existing files are skipped, so reruns are free.
// A good showreel kit: dot_pop, click, whoosh, whoosh_big, laser, sub_boom, glitch, ticks,
// shimmer, tape_stop, final_hit, plus brand-native sounds (typing, a notification bell, a like pop).
// Needs the DeepSpace CLI, logged in: `npm install -g deepspace && deepspace auth login`.
import { readFileSync, existsSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { run, download } from './media.mjs';

const [kitFile, outDir] = process.argv.slice(2);
if (!kitFile || !outDir) { console.error('Usage: node sfx.mjs kit.json <out-dir>'); process.exit(1); }
const kit = JSON.parse(readFileSync(kitFile, 'utf8'));
mkdirSync(outDir, { recursive: true });
await Promise.all(Object.entries(kit).map(async ([name, [text, seconds]]) => {
  const out = join(outDir, `${name}.mp3`);
  if (existsSync(out)) return console.log(name, 'exists');
  try {
    const d = await run('elevenlabs/sound-effects/v3', { text, duration_seconds: Math.max(0.5, seconds), prompt_influence: 0.6 }, { minutes: 5 });
    await download(d.output.audio.url, out);
    console.log(name, 'saved');
  } catch (e) { console.log(name, 'ERROR', e.message.slice(0, 200)); process.exitCode = 1; }
}));
