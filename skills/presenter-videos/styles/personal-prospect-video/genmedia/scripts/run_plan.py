#!/usr/bin/env python3
"""Run one reviewed fal stage through DeepSpace; persist submissions before any status polling."""
import argparse
import base64
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

DEEPSPACE = ['deepspace', 'integrations', 'invoke']
DEFAULT_HOLD_USD = 2
SYNC_TIMEOUT_SECONDS = 20 * 60  # a sync stage stops waiting after this; --poll resumes it


def load_plan(path):
    plan = json.loads(Path(path).read_text(encoding='utf-8'))
    if plan.get('version') != 1 or not isinstance(plan.get('stages'), list):
        raise ValueError('Expected plan version 1 with stages')
    seen = set()
    for stage in plan['stages']:
        name = stage.get('id', '')
        if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', name) or name in seen:
            raise ValueError('Stage IDs must be unique safe names')
        seen.add(name)
        endpoint = stage.get('endpoint', '')
        if not re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+', endpoint):
            raise ValueError('Invalid endpoint')
        if not isinstance(stage.get('inputs'), dict) or not stage['inputs']:
            raise ValueError('Inputs must be a nonempty object')
        for key in stage['inputs']:
            if not re.fullmatch(r'[a-z][a-z0-9_]*', key):
                raise ValueError('Invalid input parameter')
        if not isinstance(stage.get('async', True), bool):
            raise ValueError('async must be boolean')
        hold = stage.get('max_cost_usd', DEFAULT_HOLD_USD)
        if not isinstance(hold, (int, float)) or not 0 < hold <= 50:
            raise ValueError('max_cost_usd must be a number above 0 and at most 50')
    return plan


def inline_files(value, base):
    """Replace "file:<path>" values with data URIs, since DeepSpace has no upload step."""
    if isinstance(value, dict):
        return {k: inline_files(v, base) for k, v in value.items()}
    if isinstance(value, list):
        return [inline_files(v, base) for v in value]
    if isinstance(value, str) and value.startswith('file:'):
        path = (base / value[5:]).resolve()
        mime = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
        return f'data:{mime};base64,' + base64.b64encode(path.read_bytes()).decode()
    return value


def command(stage, base=Path('.')):
    """The fal/run-model request body for one stage."""
    return {'model_id': stage['endpoint'], 'input': inline_files(stage['inputs'], Path(base)),
            'maxCostUsd': stage.get('max_cost_usd', DEFAULT_HOLD_USD)}


def call(target, body):
    """Invoke one DeepSpace integration endpoint and return its JSON result."""
    # A body file, not stdin: inline data URIs make large bodies, and piped stdin can arrive cut short.
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
        json.dump(body, f)
    try:
        result = subprocess.run(DEEPSPACE + [target, '--body-file', f.name, '--json', '-y'],
                                capture_output=True, text=True)
    finally:
        os.unlink(f.name)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        raise OSError(f'{target} returned no JSON: {(result.stdout + result.stderr)[-500:]}')


def save(path, data):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8', newline='\n')
    temp.replace(path)


def media_urls(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key == 'url' and isinstance(item, str) and item.startswith('http'):
                yield item
            else:
                yield from media_urls(item)
    elif isinstance(value, list):
        for item in value:
            yield from media_urls(item)


def download(output, folder, stage_id):
    files = []
    for index, url in enumerate(media_urls(output)):
        ext = Path(url.split('?')[0]).suffix or '.bin'
        path = folder / f'{stage_id}-{index}{ext}'
        subprocess.run(['curl', '-fsSL', '-o', str(path), url], check=True)
        files.append({'path': str(path), 'url': url})
    return files


def check(record, state, stage_id, invoke):
    data = invoke('fal/get-result', {'request_id': record['submission']['data']['jobId']}).get('data') or {}
    record['last_status'] = {k: v for k, v in data.items() if k not in ('output', 'result')}
    status = str(data.get('status', '')).upper()
    if status == 'COMPLETED':
        output = data.get('output') or data.get('result') or {}
        record['output'] = output
        record['downloaded_files'] = download(output, state / (stage_id + '-files'), stage_id)
        record['phase'] = 'complete'
    elif status in ('FAILED', 'ERROR', 'CANCELLED'):
        record['phase'] = 'failed'
    # Any other status keeps polling possible. Do not claim completion.
    return record


def run(plan_path, stage_id, state, execute=False, poll=False, invoke=call, wait_seconds=6,
        sync_timeout=SYNC_TIMEOUT_SECONDS):
    plan = load_plan(plan_path)
    stage = next((s for s in plan['stages'] if s['id'] == stage_id), None)
    if stage is None:
        raise ValueError('Unknown stage')
    digest = hashlib.sha256(json.dumps(stage, sort_keys=True).encode()).hexdigest()
    state = Path(state)
    if not execute and not poll:
        return {'dry_run': True, 'stage': stage_id, 'target': 'fal/run-model', 'body': {
            'model_id': stage['endpoint'], 'input': stage['inputs'],
            'maxCostUsd': stage.get('max_cost_usd', DEFAULT_HOLD_USD)}}
    if 'REPLACE_' in json.dumps(stage):
        raise ValueError('Replace example inputs before execution')
    state.mkdir(parents=True, exist_ok=True)
    record_path = state / (stage_id + '.json')
    lock = state / (stage_id + '.lock')
    # Exclusive lock prevents two agents from submitting the same stage together.
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        os.close(fd)
        if poll:
            record = json.loads(record_path.read_text(encoding='utf-8'))
            if record['digest'] != digest:
                raise ValueError('Stage changed: reconcile saved request before continuing')
            if record.get('phase') == 'complete':
                return record
            if not (record.get('submission') or {}).get('data', {}).get('jobId'):
                raise ValueError('No saved request ID: reconcile the uncertain submission manually')
            record = check(record, state, stage_id, invoke)
            save(record_path, record)
            return record
        if record_path.exists():
            previous = json.loads(record_path.read_text(encoding='utf-8'))
            # A rejected submission created no job and released its hold, so it may be resubmitted.
            if previous.get('phase') != 'rejected':
                raise ValueError('Stage already attempted: use --poll or reconcile it manually')
        record = {'digest': digest, 'stage': stage_id, 'endpoint': stage['endpoint'], 'phase': 'submitting'}
        save(record_path, record)
        # Retry only a refused rate-limited call (no job, hold released). Never retry a lost
        # response: the server may charge before it is lost.
        (state / (stage_id + '-files')).mkdir(exist_ok=True)
        body = command(stage, Path(plan_path).resolve().parent)
        for attempt in range(1, 6):
            result = invoke('fal/run-model', body)
            if result.get('billing') != 'released' or '429' not in str(result.get('error')):
                break
            time.sleep(wait_seconds * 3 * attempt)
        record['submission'] = result
        if (result.get('data') or {}).get('jobId'):
            record['phase'] = 'submitted'
        elif result.get('billing') == 'released':
            record['phase'] = 'rejected'
        save(record_path, record)
        if record['phase'] == 'submitted' and not stage.get('async', True):
            deadline = time.monotonic() + sync_timeout
            while record['phase'] == 'submitted' and time.monotonic() < deadline:
                time.sleep(wait_seconds)
                record = check(record, state, stage_id, invoke)
            save(record_path, record)
        return record
    finally:
        lock.unlink()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('plan')
    p.add_argument('--stage', required=True)
    p.add_argument('--state', default='./production-state')
    modes = p.add_mutually_exclusive_group()
    modes.add_argument('--execute', action='store_true')
    modes.add_argument('--poll', action='store_true')
    args = p.parse_args()
    try:
        print(json.dumps(run(args.plan, args.stage, args.state, args.execute, args.poll), indent=2))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        p.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()
