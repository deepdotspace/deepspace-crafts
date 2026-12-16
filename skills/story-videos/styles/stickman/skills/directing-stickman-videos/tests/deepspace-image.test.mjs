// Offline unit tests for the DeepSpace image adapter, cutout hygiene, and the provider routing guide.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { createCanvas, loadImage } from '@napi-rs/canvas';
import { cutoutOuterBackground, gptImageSize, lockRegionOntoBefore, resolveImageModel } from '../scripts/deepspace-image.mjs';
import { auditBStyleBreathingPace } from '../scripts/b-style-quality.mjs';

const ROOT = fileURLToPath(new URL('../', import.meta.url));
const SCRIPT = path.join(ROOT, 'scripts/deepspace-image.mjs');

test('DeepSpace image adapter prints offline --help with setup and models', () => {
  const r = spawnSync(process.execPath, [SCRIPT, '--help'], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  assert.match(r.stdout, /npm install -g deepspace && deepspace auth login/);
  assert.match(r.stdout, /--allow-network/);
  assert.match(r.stdout, /openai\/gpt-image-2\/edit/);
  assert.doesNotMatch(r.stdout, /apimart|API_KEY/i);
});

test('resolveImageModel picks the edit model for references and validates sizes', () => {
  const textOnly = resolveImageModel(undefined, '1k', 0);
  assert.equal(textOnly.falModel, 'openai/gpt-image-2');
  assert.equal(textOnly.resolution, '1K');

  const referenced = resolveImageModel(undefined, '2K', 2);
  assert.equal(referenced.falModel, 'openai/gpt-image-2/edit');
  assert.equal(referenced.maxRefs, 15);

  assert.equal(resolveImageModel('nano-banana-2-edit', '2K', 2).falModel, 'fal-ai/nano-banana-2/edit');
  assert.deepEqual(gptImageSize('16:9', '2K'), { width: 2720, height: 1536 });
  assert.deepEqual(gptImageSize('1:1', '4K'), { width: 2880, height: 2880 });
  assert.throws(() => gptImageSize('4:1', '1K'), /at most 3:1/);

  assert.equal(resolveImageModel('nano-banana-pro-edit', '4K', 1).falModel, 'fal-ai/nano-banana-pro/edit');
  assert.equal(resolveImageModel('vendor/some-image-model', '1K', 0).falModel, 'vendor/some-image-model');

  assert.throws(() => resolveImageModel('unknown-model', '1K', 0), /Supported --model values/);
  assert.throws(() => resolveImageModel('nano-banana-2-edit', '3K', 1), /Supported --size values/);
  assert.throws(() => resolveImageModel('nano-banana-3', '1K', 1), /takes no reference images/);
});

test('DeepSpace image adapter blocks network calls unless --allow-network is passed', () => {
  const r = spawnSync(process.execPath, [SCRIPT, '--prompt', 'test', '--output', 'out.png'], {
    encoding: 'utf8',
  });
  assert.notEqual(r.status, 0);
  assert.match(r.stderr, /Network disabled; require explicit --allow-network/);
});

test('DeepSpace image adapter refuses to overwrite existing output or prior request receipt', t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'deepspace-receipt-guard-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const out = path.join(dir, 'cel.png');
  fs.writeFileSync(`${out}.request.json`, '{"status":"submitted_or_unknown"}');

  const r = spawnSync(process.execPath, [SCRIPT, '--prompt', 'test', '--output', out, '--allow-network'], {
    encoding: 'utf8',
  });
  assert.notEqual(r.status, 0);
  assert.match(r.stderr, /Output or prior request receipt exists/);
});

test('cutoutOuterBackground strips warm-cream outer ground while preserving pure-white stickman head', async t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'deepspace-cutout-test-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));

  const c = createCanvas(120, 120);
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#F5F2EB';
  ctx.fillRect(0, 0, 120, 120);
  ctx.fillStyle = '#FFFFFF';
  ctx.strokeStyle = '#181210';
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.arc(60, 60, 28, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  const outPath = path.join(dir, 'cutout.png');
  const dims = await cutoutOuterBackground(c.toBuffer('image/png'), outPath);
  assert.ok(dims.w >= 56 && dims.w <= 74);

  const outImg = await loadImage(fs.readFileSync(outPath));
  const check = createCanvas(outImg.width, outImg.height);
  const cctx = check.getContext('2d');
  cctx.drawImage(outImg, 0, 0);
  const cornerAlpha = cctx.getImageData(0, 0, 1, 1).data[3];
  const centerPixel = cctx.getImageData(Math.floor(outImg.width / 2), Math.floor(outImg.height / 2), 1, 1).data;
  assert.equal(cornerAlpha, 0, 'Outer cream background must become transparent');
  assert.equal(centerPixel[3], 255, 'Enclosed white stickman head must remain opaque');
  assert.ok(centerPixel[0] > 245 && centerPixel[1] > 245 && centerPixel[2] > 245);
});

test('provider guide routes every paid call through DeepSpace with no referral links or keys', () => {
  const rec = fs.readFileSync(path.join(ROOT, 'references/recommended-api-providers.md'), 'utf8');
  const play = fs.readFileSync(path.join(ROOT, 'references/cross-platform-code-animation.md'), 'utf8');
  assert.match(rec, /explicit user choice → selected style contract → available configured route/);
  assert.match(rec, /npm install -g deepspace/);
  assert.match(rec, /scripts\/deepspace-image\.mjs/);
  assert.match(rec, /bytedance\/seedance-2\.0\/mini\/text-to-video/);
  assert.match(rec, /bytedance\/seedance-2\.0\/mini\/reference-to-video/);
  assert.match(rec, /B3 · Retro TV.*0` API calls/);
  assert.match(rec, /B7 · Pixel Theater.*0` API calls/);
  assert.match(rec, /B9 · Whiteboard Sketch.*0` API calls/);
  assert.match(rec, /B10 · Slice of Life.*0` API calls/);
  const gettingStarted = fs.readFileSync(path.join(ROOT, 'references/getting-started.md'), 'utf8');
  for (const doc of [rec, play, gettingStarted]) {
    assert.doesNotMatch(doc, /apimart|deeptime|utm_|API_KEY/i);
    assert.doesNotMatch(doc, /\/Users\/|\/Volumes\/|sk-[A-Za-z0-9_-]{12,}/);
  }
});

test('all B1-B9 primary style docs wire explicit bundled references or pure-code engines and pass portability audit', async () => {
  const imageBackedChecks = [
    ['references/b1-minimal-handdrawn.md', '--reference assets/b1/character-acting-reference.png', 'assets/b1/character-acting-reference.png'],
    ['references/b2-colorful-handdrawn.md', '--reference assets/b2/approved-style-board.jpg', 'assets/b2/approved-style-board.jpg'],
    ['references/b4-survival-storytelling.md', '--reference assets/b4/reference-01-motor-room.png', 'assets/b4/reference-01-motor-room.png'],
    ['references/b5-character-explainer.md', '--reference assets/b5/reference/0000.png', 'assets/b5/reference/0000.png'],
    ['references/b6-dynamic-meme.md', '--reference assets/b6/reference/approved-character-v21b.png', 'assets/b6/reference/approved-character-v21b.png'],
    ['references/b8-greek-mythology.md', '--reference assets/b8/olympian-pantheon-v1/', 'assets/b8/olympian-pantheon-v1/olympian-pantheon-board.jpg'],
  ];
  for (const [docRel, expectedFlag, assetRel] of imageBackedChecks) {
    const content = fs.readFileSync(path.join(ROOT, docRel), 'utf8');
    assert.ok(content.includes(expectedFlag), `${docRel} must explicitly instruct ${expectedFlag}`);
    assert.ok(fs.existsSync(path.join(ROOT, assetRel)), `Missing bundled reference asset: ${assetRel}`);
    assert.doesNotMatch(content, /\/Users\/|\/Volumes\/|sk-[A-Za-z0-9_-]{12,}/);
  }

  const codeStyleChecks = [
    ['references/b3-television.md', 'scripts/b3_crt_engine.py', 'assets/b3/public-showcases/b3-tv-night-signal.mp4'],
    ['references/b7-pixel-theater.md', 'scripts/b7_pure_pixel_kit.py', 'assets/b7/professions-approved.png'],
    ['references/b9-live-sketch.md', 'scripts/b9_check_stroke_schedule.py', 'assets/b9/reference-index.json'],
  ];
  for (const [docRel, scriptRel, assetRel] of codeStyleChecks) {
    const content = fs.readFileSync(path.join(ROOT, docRel), 'utf8');
    assert.ok(content.includes(scriptRel), `${docRel} must reference ${scriptRel}`);
    assert.ok(fs.existsSync(path.join(ROOT, scriptRel)), `Missing script: ${scriptRel}`);
    assert.ok(fs.existsSync(path.join(ROOT, assetRel)), `Missing asset: ${assetRel}`);
    assert.doesNotMatch(content, /\/Users\/|\/Volumes\/|sk-[A-Za-z0-9_-]{12,}/);
  }

  const crossPlatformScripts = [
    'scripts/deepspace-image.mjs',
    'scripts/b-audio-mixer.mjs',
    'scripts/b-code-motion-kit.mjs',
    'scripts/b1-ui-kit.mjs',
    'scripts/b4-lock-region.mjs',
    'scripts/b5-caption-rig-kit.mjs',
    'scripts/edge-tts-narrate.mjs',
    'scripts/b3_crt_engine.py',
    'scripts/b6_b8_plate_compositor.py',
    'scripts/b6_b8_youtube_stage_engine.py',
    'scripts/b7_pure_pixel_kit.py',
    'scripts/b8_cinema_presentation_engine.py',
    'scripts/b9_sketch_kit.py',
  ];
  for (const scriptRel of crossPlatformScripts) {
    const full = path.join(ROOT, scriptRel);
    assert.ok(fs.existsSync(full), `Missing cross-platform script: ${scriptRel}`);
    const src = fs.readFileSync(full, 'utf8');
    assert.doesNotMatch(src, /\/Users\/|\/Volumes\/|sk-[A-Za-z0-9_-]{12,}/, `${scriptRel} leaked local path or secret`);
  }
  for (const fontFile of ['ComicNeue-Regular.ttf', 'ComicNeue-Bold.ttf', 'OFL-ComicNeue.txt', 'Poppins-Bold.ttf', 'Poppins-SemiBold.ttf', 'Poppins-ExtraBold.ttf', 'AmaticSC-Regular.ttf', 'AmaticSC-Bold.ttf']) {
    assert.ok(fs.existsSync(path.join(ROOT, 'assets/fonts', fontFile)), `Missing bundled font asset: ${fontFile}`);
  }
  assert.match(fs.readFileSync(path.join(ROOT, 'scripts/b-audio-mixer.mjs'), 'utf8'), /pcm_s16le/);
  assert.equal(auditBStyleBreathingPace({ style: 'B1', shots: [{ id: 's1', start: 0, end: 2.5, layers: [{ type: 'text', from: 0.9 }] }] }, [{ word: 'go', start: 0.9, end: 1.1 }]).ok, true);
  assert.equal(auditBStyleBreathingPace({ style: 'B1', shots: [{ id: 's1', start: 0, end: 2.5, layers: [{ id: 'a', type: 'image', from: 0.4 }, { id: 'b', type: 'image', from: 0.6 }, { id: 'c', type: 'image', from: 0.8 }, { id: 'd', type: 'image', from: 1.0 }] }] }).ok, false);
  assert.equal(auditBStyleBreathingPace({ style: 'B1', shots: [{ id: 's1', start: 0, end: 2.5, layers: [{ id: 'hero', type: 'image', motion: { role: 'actor' }, path: 'hero.png', keys: [{ t: 0, x: 700 }, { t: 1.2, x: 720 }] }] }] }).ok, false);
  const { wordAt, relWordAt } = await import('../scripts/b-code-motion-kit.mjs');
  const sampleWords = [{ word: 'One', start: 0.25 }, { word: 'tab', start: 0.82 }, { word: 'pings.', start: 2.45 }];
  assert.equal(wordAt(sampleWords, 'tab'), 0.82);
  assert.equal(relWordAt(sampleWords, 0.20, 'pings'), 2.25);
  const b5Kit = await import('../scripts/b5-caption-rig-kit.mjs');
  for (const fn of ['drawB5CartoonGlove', 'drawB5NormalStickman', 'solveB5LimbIK', 'B5_NORMAL_ACTOR', 'drawB5PresenterRig']) {
    assert.ok(b5Kit[fn], `Missing B5 arm-geometry export: ${fn}`);
  }
  const b6b8Doc = fs.readFileSync(path.join(ROOT, 'references/b6-b8-cross-platform-production.md'), 'utf8');
  assert.match(b6b8Doc, /Prioritize `gpt-image-2` by Default/);
});

test('lockRegionOntoBefore isolates B4 state changes cleanly to the declared region with zero outside drift', async t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'b4-lock-region-test-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const makeImg = (bg, box) => {
    const c = createCanvas(128, 72), ctx = c.getContext('2d');
    ctx.fillStyle = bg; ctx.fillRect(0, 0, 128, 72);
    ctx.fillStyle = box; ctx.fillRect(72, 22, 28, 28);
    return c.toBuffer('image/png');
  };
  const beforePath = path.join(dir, 'before.png');
  const afterPath = path.join(dir, 'after.png');
  const lockedPath = path.join(dir, 'locked.png');
  fs.writeFileSync(beforePath, makeImg('#101216', '#20242A'));
  fs.writeFileSync(afterPath, makeImg('#14171D', '#E0483E'));
  await lockRegionOntoBefore(beforePath, afterPath, lockedPath, { region: { x: 640, y: 160, w: 400, h: 400 }, feather: 4 });
  const beforeImg = await loadImage(fs.readFileSync(beforePath));
  const lockedImg = await loadImage(fs.readFileSync(lockedPath));
  const readCorner = img => {
    const c = createCanvas(img.width, img.height), ctx = c.getContext('2d');
    ctx.drawImage(img, 0, 0);
    return [...ctx.getImageData(10, 10, 1, 1).data, ...ctx.getImageData(86, 36, 1, 1).data];
  };
  const bPix = readCorner(beforeImg), lPix = readCorner(lockedImg);
  assert.deepEqual(bPix.slice(0, 4), lPix.slice(0, 4), 'Outside-region pixel must remain bit-identical to before image');
  assert.ok(lPix[4] > 180 && lPix[5] < 100, 'Inside-region center pixel must adopt new state color');
});
