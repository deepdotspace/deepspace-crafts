#!/usr/bin/env node
// Optional one-shot Gemini adapter through DeepSpace; no generation is performed by installation/tests.
// speech -> fal google/gemini-3.8-flash-tts (Google prebuilt voices); image -> gemini/generate-image (text prompt only).
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import crypto from 'node:crypto';
import {spawnSync} from 'node:child_process';
import sharp from 'sharp';
import {invoke, runFal, download, decodeDataUrl} from './deepspace.mjs';
const [kind, ...args] = process.argv.slice(2);
const value = flag => args[args.indexOf(flag) + 1];
const optional = flag => args.includes(flag) && value(flag) && !value(flag).startsWith('--') ? value(flag) : undefined;
const required = flag => { const v = optional(flag); if (!v) throw new Error(`Required ${flag}`); return v; };

// Keep the receipt's promise of one native-format file: WAV passes through, anything else is transcoded locally.
function toWav(bytes, mimeType) {
  if (/^audio\/(x-)?wav$/i.test(mimeType) || bytes.subarray(0, 4).toString() === 'RIFF') return bytes;
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'gemini-media-'));
  try {
    const src = path.join(dir, 'source'), dst = path.join(dir, 'out.wav');
    fs.writeFileSync(src, bytes);
    const r = spawnSync(process.env.FFMPEG || 'ffmpeg', ['-v', 'error', '-i', src, '-c:a', 'pcm_s16le', dst], {encoding: 'utf8'});
    if (r.status !== 0) throw new Error(`Could not convert ${mimeType || 'unknown'} audio to WAV: ${(r.stderr || r.error?.message || '').slice(-300)}`);
    return fs.readFileSync(dst);
  } finally { fs.rmSync(dir, {recursive: true, force: true}); }
}

async function main() {
  if (!['speech', 'image'].includes(kind)) throw new Error('Use speech or image');
  if (kind === 'speech' && args.includes('--direction')) throw new Error('Autopilot uses the selected named voice without extra voice/style instructions; remove --direction');
  if (!args.includes('--allow-network')) throw new Error('Network disabled; require explicit --allow-network after user authorization');
  if (args.includes('--reference')) throw new Error('Reference images: use scripts/deepspace-image.mjs --reference instead');
  const model = optional('--model'); if (model && !/^[a-zA-Z0-9._/-]+$/.test(model)) throw new Error('Invalid model ID');
  const output = path.resolve(required('--output')), receipt = `${output}.request.json`;
  if (fs.existsSync(output) || fs.existsSync(receipt)) throw new Error('Output or prior request receipt exists; inspect it before any retry');
  const input = fs.readFileSync(required(kind === 'speech' ? '--text' : '--prompt'), 'utf8');
  if (kind === 'speech' && !/\.wav$/i.test(output)) throw new Error('Expected a .wav destination');
  if (kind === 'image' && !/\.png$/i.test(output)) throw new Error('Expected a .png destination');
  const voice = kind === 'speech' ? required('--voice') : undefined;
  fs.mkdirSync(path.dirname(output), {recursive: true});
  const record = {kind, model: model || (kind === 'speech' ? 'google/gemini-3.8-flash-tts' : 'default'), requested_at: new Date().toISOString(), receipt_id: crypto.randomUUID(), status: 'submitted_or_unknown', warning: 'One request only; inspect DeepSpace usage before retrying'};
  fs.writeFileSync(receipt, JSON.stringify(record, null, 2), {flag: 'wx'});
  try {
    let bytes;
    if (kind === 'speech') {
      const run = await runFal(record.model, {prompt: input, voice}, Math.max(0.5, input.length * 0.0001));
      record.request_id = run.requestId;
      if (run.cost != null) record.cost_usd = Number(run.cost);
      const url = run.output?.audio?.url;
      if (!url) throw new Error('No audio returned; inspect request_id in the receipt');
      const audio = await download(url);
      bytes = toWav(audio.bytes, run.output.audio.content_type || audio.mimeType);
    } else {
      const res = invoke('gemini/generate-image', {prompt: input, ...(model ? {model} : {}), ...(optional('--aspect') ? {aspectRatio: optional('--aspect')} : {}), ...(optional('--size') ? {imageSize: optional('--size')} : {})}, {timeoutMs: 600000});
      if (!res.ok) throw new Error(`gemini/generate-image: ${res.error || 'failed'}`);
      if (typeof res.data.costUsd === 'number') record.provider_cost_usd = res.data.costUsd;
      record.model = res.data.model || record.model;
      const first = String(res.data.base64Images?.[0] || '');
      const image = first.startsWith('data:') ? decodeDataUrl(first) : {mimeType: 'image/png', bytes: Buffer.from(first, 'base64')};
      if (!image.bytes.length) throw new Error('No image returned; inspect the request receipt');
      if (!image.mimeType.startsWith('image/')) throw new Error(`Expected an image, got ${image.mimeType}`);
      bytes = image.mimeType === 'image/png' ? image.bytes : await sharp(image.bytes).png().toBuffer();
    }
    fs.writeFileSync(output, bytes, {flag: 'wx'});
    Object.assign(record, {status: 'complete', output, sha256: crypto.createHash('sha256').update(bytes).digest('hex')});
  } catch (e) { record.status = 'failed_or_unknown'; record.error = e.message; throw e; }
  finally { fs.writeFileSync(receipt, JSON.stringify(record, null, 2)); }
  console.log(JSON.stringify({output, receipt}));
}
main().catch(e => { console.error(e.message); process.exitCode = 1; });
