#!/usr/bin/env node
// scripts/ds.mjs : paid pictures, moving shots, voice, sound and music through the DeepSpace CLI (references/deepspace.md).
// Usage:
//   node ds.mjs price <model_id>                                  runnable + fal's price unit, read live before asking
//   node ds.mjs run <model_id> <input.json | '{...}'> <out-file> [maxCostUsd=5]
//                                                                 submit, wait (DS_WAIT_MIN, default 20 minutes), download the first picture/clip/sound; prints {file,url,jobId[,costUsd]}
//   node ds.mjs speech <text.txt | "text"> <out.mp3> [voice_id] [model_id]   ElevenLabs voice, decoded to a file
// Needs `deepspace` on PATH and `deepspace auth login` done once. Usage is billed to the DeepSpace account.
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const busy = (r) => /\b429\b|Too Many Requests|Rate limit/i.test(JSON.stringify(r));

function invoke(target, body) {
  const p = spawnSync('deepspace', ['integrations', 'invoke', target, '--json', '-y', '--timeout', '300000', '-f', '-'],
    { input: JSON.stringify(body), encoding: 'utf8', maxBuffer: 512 * 1024 * 1024, shell: process.platform === 'win32' });
  if (p.error) throw new Error(`deepspace CLI not found (npm install -g deepspace): ${p.error.message}`);
  try { return JSON.parse(p.stdout); } catch { return { ok: false, error: (p.stdout || '') + (p.stderr || '') }; }
}

async function invokeRetry(target, body, tries = 30) {
  for (let i = 0; ; i++) {
    const r = invoke(target, body);
    if (r.ok !== false || !busy(r) || i >= tries) return r;
    console.error(`${target}: provider busy, sending again (not charged)`);
    await sleep(Math.min(60, 10 + 5 * i) * 1000);
  }
}

const mediaUrl = (o) => o && (o.images?.[0]?.url || o.image?.url || o.video?.url || o.audio?.url || o.audio_file?.url || o.audio_url?.url);

async function run(model, input, out, maxCostUsd) {
  const job = await invokeRetry('fal/run-model', { model_id: model, input, maxCostUsd });
  const id = job.data?.jobId;
  if (!id) throw new Error(JSON.stringify(job).slice(0, 800));
  const deadline = Date.now() + Number(process.env.DS_WAIT_MIN || 20) * 60000;
  for (;;) {
    await sleep(6000);
    const r = invoke('fal/get-result', { request_id: id });
    // a failed or unreadable status check (busy, a passing network or fal error) means still pending, not failed
    if (r.ok === false) { if (Date.now() > deadline) break; continue; }
    const d = r.data || {};
    if (/COMPLETED/i.test(d.status || '') || d.output || d.result) {
      const o = d.output || d.result || {};
      const url = mediaUrl(o);
      if (!url) throw new Error('no media in result: ' + JSON.stringify(o).slice(0, 800));
      const res = await fetch(url);
      if (!res.ok) throw new Error(`download failed (${res.status}) for ${url}; jobId ${id}`);
      fs.writeFileSync(out, Buffer.from(await res.arrayBuffer()));
      return { file: out, url, costUsd: d.costUsd, jobId: id };
    }
    if (/FAIL|ERROR|CANCEL/i.test(d.status || '')) throw new Error(JSON.stringify(r).slice(0, 800));
    if (Date.now() > deadline) break;
  }
  // the job keeps running if we stop waiting: never submit it again, collect it with its jobId
  throw new Error(`still running after ${process.env.DS_WAIT_MIN || 20} min; collect it later with: deepspace integrations invoke fal/get-result --json -y -d '{"request_id":"${id}"}'  (jobId ${id})`);
}

const [cmd, a, b, c, d] = process.argv.slice(2);
try {
  if (cmd === 'price') {
    // fal's price lookup can fail under load and then reads runnable:false; it is read again a few times.
    let m = {};
    for (let i = 0; i < 4; i++) { m = (await invokeRetry('fal/get-model', { model_id: a })).data || {}; if (m.runnable) break; await sleep(5000); }
    console.log(JSON.stringify({ model: a, runnable: m.runnable, pricing: m.pricing }));
  } else if (cmd === 'run') {
    const input = fs.existsSync(b) ? JSON.parse(fs.readFileSync(b, 'utf8')) : JSON.parse(b);
    console.log(JSON.stringify(await run(a, input, c, Number(d || 5))));
  } else if (cmd === 'speech') {
    const text = fs.existsSync(a) ? fs.readFileSync(a, 'utf8').trim() : a;
    const body = { text, ...(c ? { voice_id: c } : {}), ...(d ? { model_id: d } : {}) };
    const r = await invokeRetry('elevenlabs/generate-speech', body);
    const u = r.data?.audioUrl;
    if (!u) throw new Error(JSON.stringify(r).slice(0, 800));
    fs.writeFileSync(b, Buffer.from(u.split(',', 2)[1], 'base64'));
    console.log(JSON.stringify({ file: b, chars: text.length, voice_id: r.data.voice_id, model_id: r.data.model_id }));
  } else {
    console.error(fs.readFileSync(new URL(import.meta.url), 'utf8').split('\n').slice(1, 8).join('\n'));
    process.exit(2);
  }
} catch (e) { console.error(String(e.message || e)); process.exit(1); }
