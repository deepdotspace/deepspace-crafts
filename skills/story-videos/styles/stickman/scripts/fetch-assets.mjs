// Node entry to fetch_assets.py: download a media group on first use, before a script reads it.
import path from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const SCRIPT = path.join(path.dirname(fileURLToPath(import.meta.url)), 'fetch_assets.py');
const ready = new Set();

export function ensureAssets(...groups) {
  const wanted = groups.filter(group => !ready.has(group));
  if (!wanted.length) return;
  const result = spawnSync('python3', [SCRIPT, ...wanted], {stdio: ['ignore', 'ignore', 'inherit']});
  if (result.error || result.status !== 0) throw new Error(`Could not download media group(s) ${wanted.join(', ')}; run: python3 scripts/fetch_assets.py ${wanted.join(' ')}`);
  wanted.forEach(group => ready.add(group));
}
