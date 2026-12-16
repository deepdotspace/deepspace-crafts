// Calls DeepSpace integrations through the `deepspace` CLI (npm install -g deepspace && deepspace auth login).
// Usage is billed to the user's DeepSpace account at the provider's cost; no provider API keys are needed.
import {spawnSync} from 'node:child_process';

const sleep = ms => new Promise(res => setTimeout(res, ms));

// timeoutMs raises the CLI's 120 s default for long synchronous calls (a timed-out call may still be billed).
export function invoke(target, body, {timeoutMs} = {}) {
  // The body goes through stdin (-f -) so user text never needs shell quoting and large data-URI references never hit argument-length limits.
  const args = ['integrations', 'invoke', target, '--json', '-y', '-f', '-', ...(timeoutMs ? ['--timeout', String(timeoutMs)] : [])];
  const r = spawnSync(process.env.DEEPSPACE_BIN || 'deepspace', args, {input: JSON.stringify(body), encoding: 'utf8', maxBuffer: 512 * 1024 * 1024});
  if (r.error) throw new Error(`Could not run the deepspace CLI (${r.error.message}); install it with: npm install -g deepspace && deepspace auth login`);
  try { return JSON.parse(r.stdout); } catch { throw new Error(`${target} failed: ${(r.stdout || r.stderr || '').slice(-600)}`); }
}

// Only a clear platform refusal (rate limit) means no job was started, so only that is safe to resubmit.
const rateLimited = res => !res.ok && /\b429\b|rate limit/i.test(JSON.stringify(res).slice(0, 800));

// Start a fal model run, poll until it completes, and return {output, cost, requestId}.
// timeoutMs bounds the wait (5 minutes suits images, 20 minutes suits video); a timeout reports the
// request id instead of resubmitting, because the first job may still be running and billed.
export async function runFal(modelId, input, maxCostUsd, {timeoutMs = 5 * 60 * 1000} = {}) {
  let job;
  for (let attempt = 0; attempt < 8; attempt++) {
    job = invoke('fal/run-model', {model_id: modelId, input, maxCostUsd});
    if (job.ok || !rateLimited(job)) break;
    await sleep(Math.min(60000, 15000 * (attempt + 1)));
  }
  if (!job.ok) throw new Error(`fal/run-model ${modelId}: ${job.error || JSON.stringify(job).slice(0, 400)}`);
  const requestId = job.data.jobId;
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    await sleep(6000);
    // A failed or unreadable poll (a passing network or fal error) counts as still pending until the deadline.
    let res;
    try { res = invoke('fal/get-result', {request_id: requestId}); } catch { continue; }
    if (!res.ok) continue;
    const d = res.data || {};
    if (d.status === 'COMPLETED') return {output: d.output || d.result, cost: d.cost ?? d.costUsd ?? null, requestId};
    if (['FAILED', 'ERROR', 'CANCELLED'].includes(d.status)) throw new Error(`fal run ${requestId} ${d.status}`);
  }
  throw new Error(`fal run ${requestId} did not finish within ${Math.round(timeoutMs / 60000)} min; it may still be running, so do not resubmit. Check it with: deepspace integrations invoke fal/get-result --json -y -f - <<< '{"request_id":"${requestId}"}'`);
}

export async function download(url) {
  const res = await fetch(url, {signal: AbortSignal.timeout(120000)});
  if (!res.ok) throw new Error(`Download HTTP ${res.status}`);
  return {bytes: Buffer.from(await res.arrayBuffer()), mimeType: (res.headers.get('content-type') || '').split(';')[0].trim()};
}

export function decodeDataUrl(url) {
  const m = /^data:([^;,]+)[^,]*;base64,(.*)$/s.exec(url);
  if (!m) throw new Error('Expected a base64 data URL');
  return {mimeType: m[1], bytes: Buffer.from(m[2], 'base64')};
}
