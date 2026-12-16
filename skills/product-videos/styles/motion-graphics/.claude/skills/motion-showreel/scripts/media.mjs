#!/usr/bin/env node
// Minimal DeepSpace client for showreel assets: instrumental music (ElevenLabs Music), hero stills
// (Seedream 5 Pro, image-to-image from your logo), and camera moves (Kling v3 Turbo image-to-video).
// All three run on fal through `deepspace integrations invoke`, billed to your DeepSpace account at
// the provider's cost. Every command is a PAID call. Confirm with the user first.
//
//   node media.mjs music --title "Broadcast" --style "punchy electronic showreel, 128 bpm, big drop" --seconds 45 --out assets/audio
//   node media.mjs image --ref logo.png --prompt "photoreal 3D sculpture of this exact icon..." --out assets/img/hero.png
//   node media.mjs video --image assets/img/hero.png --prompt "slow orbit, object stays rigid..." --out assets/video/hero-raw.mp4
//
// Needs the DeepSpace CLI, logged in: `npm install -g deepspace && deepspace auth login`.
// Kling returns 24fps. Speed it up and re-encode all-intra for seek-safe rendering, e.g.
//   ffmpeg -i hero-raw.mp4 -an -vf "setpts=PTS/3,fps=60" -c:v libx264 -crf 16 -g 1 -keyint_min 1 -bf 0 -pix_fmt yuv420p hero-60.mp4
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { dirname, resolve, join, extname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';

const MIME = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.mp3': 'audio/mpeg', '.wav': 'audio/wav' };
const sleep = (ms) => new Promise((res) => setTimeout(res, ms));

// One `deepspace integrations invoke` call; the body goes in on stdin so large data URIs fit.
export function invoke(target, body) {
  return new Promise((res, rej) => {
    const p = spawn('deepspace', ['integrations', 'invoke', target, '--json', '-y', '-f', '-'], { shell: process.platform === 'win32' });
    let out = '', err = '';
    p.stdout.on('data', (d) => (out += d));
    p.stderr.on('data', (d) => (err += d));
    p.on('error', (e) => rej(new Error(`deepspace CLI not found (${e.message}). Run: npm install -g deepspace && deepspace auth login`)));
    p.on('close', () => {
      try { res(JSON.parse(out)); } catch { rej(new Error(`${target}: ${(out + err).slice(-400)}`)); }
    });
    p.stdin.end(JSON.stringify(body));
  });
}

// Local files go to fal as data URIs; URLs pass through.
export function asUrl(fileOrUrl) {
  if (/^(https?|data):/.test(fileOrUrl)) return fileOrUrl;
  const type = MIME[extname(fileOrUrl).toLowerCase()] ?? 'application/octet-stream';
  return `data:${type};base64,${readFileSync(fileOrUrl).toString('base64')}`;
}

// Submit a fal model through DeepSpace and poll until it finishes or `minutes` pass. maxCostUsd is
// a hold; the run is charged fal's actual cost. A submit is retried only when the platform refuses
// it with a rate limit; anything else (a timeout, a network error) is reported, never resubmitted,
// so a job that may be running is not paid for twice. Returns the result data ({ output, ... }).
export async function run(model, input, { minutes = 20, maxCostUsd = 2 } = {}) {
  let job;
  for (let attempt = 0; ; attempt++) {
    job = await invoke('fal/run-model', { model_id: model, input, maxCostUsd });
    if (job.data?.jobId) break;
    const busy = /429|rate limit/i.test(JSON.stringify(job));
    if (!busy || attempt >= 20) throw new Error(`${model} failed: ` + JSON.stringify(job).slice(0, 400));
    await sleep(15000 + attempt * 5000);
  }
  const id = job.data.jobId;
  console.log('job', id);
  const deadline = Date.now() + minutes * 60_000;
  while (Date.now() < deadline) {
    await sleep(6000);
    const r = await invoke('fal/get-result', { request_id: id }).catch(() => ({}));
    const d = r.data ?? {};
    if (/^completed$/i.test(d.status ?? '') || d.output || d.result) return { ...d, output: d.output ?? d.result };
    if (/^(failed|error|cancelled|canceled)$/i.test(d.status ?? '')) throw new Error(`job ${id} ${d.status}: ` + JSON.stringify(r).slice(0, 400));
  }
  throw new Error(`job ${id} not finished after ${minutes} min. Check it later with: deepspace integrations invoke fal/get-result --json -y -d '{"request_id":"${id}"}'`);
}

export async function download(url, out) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`download failed (${r.status}): ${url}`);
  mkdirSync(dirname(resolve(out)), { recursive: true });
  writeFileSync(out, Buffer.from(await r.arrayBuffer()));
  return out;
}

const SIZE = { '16:9': 'landscape_16_9', '9:16': 'portrait_16_9', '4:3': 'landscape_4_3', '3:4': 'portrait_4_3', '1:1': 'square_hd' };
const [cmd, ...rest] = process.argv.slice(2);
const get = (name) => { const i = rest.indexOf(`--${name}`); return i >= 0 ? rest[i + 1] : undefined; };
const isMain = process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  try {
    if (cmd === 'music') {
      const style = get('style') ?? 'punchy modern electronic motion-design showreel, instrumental, 128 bpm, starts instantly, riser into a big drop, clean modern mix, no vocals';
      const negative = get('negative') ?? 'vocals, singing, lyrics, choir, lo-fi, sad, acoustic, orchestral';
      const d = await run('elevenlabs/music/v2.5', {
        prompt: `${get('title') ?? 'Showreel'}: ${style}. Avoid: ${negative}.`,
        music_length_ms: Math.round(Number(get('seconds') ?? 45) * 1000),
        force_instrumental: true, output_format: 'mp3_44100_192',
      }, { minutes: 10 });
      const out = get('out') ?? '.';
      console.log('saved', await download(d.output.audio.url, join(out, 'take-0.mp3')));
    } else if (cmd === 'image') {
      const ref = get('ref');
      const input = { prompt: get('prompt'), image_size: SIZE[get('aspect') ?? '16:9'] ?? 'auto_2K', output_format: 'png', num_images: 1 };
      if (ref) input.image_urls = [asUrl(ref)];
      const d = await run(ref ? 'bytedance/seedream/v5/pro/edit' : 'bytedance/seedream/v5/pro/text-to-image', input, { minutes: 5 });
      console.log('saved', await download(d.output.images[0].url, get('out') ?? 'still.png'));
    } else if (cmd === 'video') {
      const d = await run('fal-ai/kling-video/v3/turbo/standard/image-to-video', {
        prompt: get('prompt'), image_url: asUrl(get('image')), duration: get('duration') ?? '5',
      });
      console.log('saved', await download(d.output.video.url, get('out') ?? 'clip-raw.mp4'));
    } else {
      console.error('Commands: music | image | video (see the header of this file)');
      process.exitCode = 1;
    }
  } catch (e) { console.error(e.message); process.exitCode = 1; }
}
