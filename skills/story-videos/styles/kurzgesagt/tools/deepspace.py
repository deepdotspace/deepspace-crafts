# Model calls through the DeepSpace CLI (npm install -g deepspace && deepspace auth login). No provider keys needed.
import json, re, subprocess, sys, time

RATE_LIMITED = re.compile(r'\b429\b|too many requests|rate.?limit', re.I)

def call(target, body):
    """One CLI call, body on stdin. Retried only when the platform clearly refused it for rate limiting."""
    for attempt in range(20):
        r = subprocess.run(['deepspace', 'integrations', 'invoke', target, '--json', '-y', '-f', '-'],
                           input=json.dumps(body), capture_output=True, text=True)
        try: d = json.loads(r.stdout)
        except ValueError: raise SystemExit(f'{target} failed: {r.stdout[-800:]} {r.stderr[-800:]}')
        if d.get('ok') or not RATE_LIMITED.search(str(d.get('error', ''))): break
        print('rate limited, retrying', file=sys.stderr); time.sleep(min(60, 10 * (attempt + 1)))
    if not d.get('ok'): raise SystemExit(f'{target} failed: {json.dumps(d)[:800]}')
    return d['data']

def fal(model_id, inp, max_cost_usd, timeout_s=600):
    """Run a fal model and wait; returns the get-result data (output in data['output'], cost in data['costUsd'])."""
    rid = call('fal/run-model', {'model_id': model_id, 'input': inp, 'maxCostUsd': max_cost_usd})['jobId']
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        time.sleep(4)
        # A failed or unreadable poll (a passing network or fal error) counts as still pending until the deadline.
        r = subprocess.run(['deepspace', 'integrations', 'invoke', 'fal/get-result', '--json', '-y', '-f', '-'],
                           input=json.dumps({'request_id': rid}), capture_output=True, text=True)
        try: d = json.loads(r.stdout).get('data') or {}
        except ValueError: continue
        if d.get('status') == 'COMPLETED': return d
        if d.get('status') in ('FAILED', 'ERROR', 'CANCELLED'): raise SystemExit(f'{model_id} {d["status"]} (request_id {rid}): {json.dumps(d)[:800]}')
    raise SystemExit(f'{model_id} still not finished after {timeout_s} s; it may still be running, so do not resubmit. Check it later with: '
                     f'deepspace integrations invoke fal/get-result --json -y -d \'{{"request_id":"{rid}"}}\'')

def download(url, path):
    subprocess.run(['curl', '-sSfL', '--retry', '3', '-o', path, url], check=True)
