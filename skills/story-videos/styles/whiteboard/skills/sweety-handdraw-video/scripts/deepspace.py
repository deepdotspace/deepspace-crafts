"""Model calls through the DeepSpace CLI (`npm install -g deepspace && deepspace auth login`); no provider keys.

    invoke('speech/text-to-speech', {...})        one integration call -> its data
    fal('google/nano-banana-3', {...}, hold=2)    fal/run-model, then poll fal/get-result until COMPLETED -> result data

Usage is billed to the user's DeepSpace account at the provider's cost. The CLI is found as `deepspace` on PATH
(override with DEEPSPACE_BIN, e.g. "npx -y deepspace").
"""
import base64
import json
import mimetypes
import os
import shlex
import subprocess
import time
from pathlib import Path

POLL_SECONDS = 6
POLL_DEADLINE_SECONDS = 15 * 60
BUSY_RETRIES = 30


def command():
    return shlex.split(os.environ.get('DEEPSPACE_BIN', 'deepspace'))


def invoke(target, body, timeout=600):
    """One `deepspace integrations invoke`; returns data, retrying while the provider is rate limited (429)."""
    for attempt in range(BUSY_RETRIES):
        # The body goes on stdin: reference images as data URIs are far longer than a command line may be.
        process = subprocess.run(command() + ['integrations', 'invoke', target, '--json', '-y', '-f', '-'], input=json.dumps(body),
                                 capture_output=True, text=True, timeout=timeout)
        try:
            reply = json.loads(process.stdout)
        except json.JSONDecodeError:
            raise RuntimeError(f'{target}: {(process.stdout + process.stderr)[-600:]} (is `deepspace auth whoami` signed in?)')
        if reply.get('ok'):
            return reply['data']
        if '429' not in json.dumps(reply)[:800]:
            raise RuntimeError(f"{target}: {reply.get('code')}: {str(reply.get('error'))[:600]}")
        time.sleep(min(60, 10 * (attempt + 1)))
    raise RuntimeError(f'{target}: still rate limited after {BUSY_RETRIES} tries')


def fal(model, model_input, hold, deadline=POLL_DEADLINE_SECONDS):
    """Run a fal model; hold (USD) is the most it may cost, the call is charged fal's actual cost. Polling stops after
    deadline seconds with the job id in the error, so a stuck job is reported, never paid for twice."""
    job = invoke('fal/run-model', {'model_id': model, 'input': model_input, 'maxCostUsd': hold})['jobId']
    stop = time.time() + deadline
    while True:
        if time.time() > stop:
            raise RuntimeError(f'{model}: job {job} not finished after {deadline // 60} min; check it with fal/get-result before running again')
        time.sleep(POLL_SECONDS)
        data = invoke('fal/get-result', {'request_id': job})
        if data.get('status') == 'COMPLETED':
            return {**data, 'request_id': job}
        if data.get('status') in ('FAILED', 'ERROR', 'CANCELLED'):
            raise RuntimeError(f'{model}: {json.dumps(data)[:600]}')


def output_of(data):
    return data.get('output') or data.get('result') or data


def cost_of(data):
    """USD the run reported, when the model reports it (Nano Banana: output.usage.cost)."""
    output = output_of(data)
    usage = (output.get('usage') or {}) if isinstance(output, dict) else {}
    return data.get('cost') or data.get('costUsd') or usage.get('cost')


def data_uri(path):
    path = Path(path)
    kind = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
    return f'data:{kind};base64,' + base64.b64encode(path.read_bytes()).decode()


def save(url, path):
    """Write a data: URI or download an https URL to path."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if url.startswith('data:'):
        path.write_bytes(base64.b64decode(url.split(',', 1)[1]))
    else:
        import requests  # carries its own CA bundle; urllib fails on Pythons without system certificates
        response = requests.get(url, headers={'User-Agent': 'sweety-handdraw-video'}, timeout=300)
        response.raise_for_status()
        path.write_bytes(response.content)
    return path
