// One DeepSpace integration call through the CLI (`deepspace integrations invoke <target> --json -y`).
// The body goes through a temp file so large inputs never hit the command-line length limit.
import { execFile } from 'node:child_process';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const DEEPSPACE = process.env.DEEPSPACE || 'deepspace';

function invoke(target, file) {
  return new Promise((resolve) => {
    execFile(DEEPSPACE, ['integrations', 'invoke', target, '--body-file', file, '--json', '-y'],
      { maxBuffer: 64 * 1024 * 1024, timeout: 180_000 },
      (err, stdout, stderr) => resolve({ err, stdout, stderr }));
  });
}

/** Returns the call's `data`. Only a rate-limited call (429) is retried: it never ran, so it was never charged. A
 *  timeout or any other failure is thrown, because a resubmitted run could be charged twice. */
export async function ds(target, body) {
  const dir = await mkdtemp(join(tmpdir(), 'ds-'));
  const file = join(dir, 'body.json');
  await writeFile(file, JSON.stringify(body));
  try {
    for (let attempt = 0; ; attempt++) {
      const { err, stdout, stderr } = await invoke(target, file);
      if (err?.code === 'ENOENT') throw new Error('The deepspace CLI is not installed. Run: npm install -g deepspace && deepspace auth login');
      let out;
      try { out = JSON.parse(stdout); } catch { throw new Error(`${target} failed: ${(stdout + stderr).slice(-600)}`); }
      if (out.ok) return out.data;
      const msg = `${target} failed: ${out.error ?? JSON.stringify(out)}`;
      if (attempt >= 5 || !/\b429\b|rate limit/i.test(msg)) throw new Error(msg);
      await new Promise((r) => setTimeout(r, 15_000 * (attempt + 1)));
    }
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}
