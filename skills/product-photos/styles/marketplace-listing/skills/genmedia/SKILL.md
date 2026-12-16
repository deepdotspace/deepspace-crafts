---
name: genmedia
description: "Run fal models from a terminal through the DeepSpace CLI. Use for model discovery, schemas, pricing, local files, execution and request recovery. Every other skill in this repo uses it for execution."
---

# Running fal models through DeepSpace

In this fork every fal call goes through the DeepSpace CLI
(`deepspace integrations invoke fal/...`). It replaces the genmedia CLI that the
upstream skills used. You need no fal key: usage is billed to the user's DeepSpace
account at fal's cost.

## Before you start

Check that the CLI is installed and signed in:

```bash
deepspace auth whoami
```

If that fails, ask the user to run:

```bash
npm install -g deepspace
deepspace auth login
```

## Critical rules

1. **Always pass `--json -y`.** `--json` gives one line of machine-readable output;
   `-y` confirms the spend, which a non-interactive agent must do up front.
   Send any body that carries a prompt or other user text from a file (`-f body.json`)
   or a quoted heredoc (`-f - <<'JSON'`), never inside a single-quoted `-d '...'`,
   where an apostrophe in the text breaks the quoting.
2. **Never invent endpoint IDs.** Discover with `fal/list-models`, then confirm with
   `fal/get-model`. Use an endpoint only when `data.runnable` is `true`. A `false`
   can be a temporary pricing lookup failure, so check once more before giving up.
3. **Inspect the schema before running.** `fal/get-model` returns the OpenAPI schema
   in `data.openapi` (the input fields are under `components.schemas.*Input`) and
   the price in `data.pricing`. Mirror the field names exactly.
4. **Every run is asynchronous.** `fal/run-model` returns a `jobId`; poll
   `fal/get-result` with it until `data.status` is `COMPLETED`, then download the
   URLs in `data.output`. `FAILED`, `ERROR` and `CANCELLED` are final. Bound the
   wait (about 5 minutes for images, 20 for video); past that, stop and report the
   `jobId` so it can be checked later.
   `maxCostUsd` (default 2, at most 50) is a hold, not the charge; endpoints priced
   per second refuse a hold below 2.
5. **Save the `jobId` immediately and never resubmit blindly.** A lost response, a
   timeout or `fetch failed` has an unknown outcome: the job may be running and a
   resubmit would charge twice, so report the error instead. Resubmit only a clear
   refusal, a fal rate limit (error 429), after a short wait.

## Command index

| genmedia (upstream) | DeepSpace |
|---------|---------|
| `genmedia models "<query>"` | `deepspace integrations invoke fal/list-models --json -y -f -` with `{"q":"<query>"}` in a quoted heredoc (also `category`, `status`, `limit`, `cursor`) |
| `genmedia models --endpoint_id <id>`, `genmedia schema <id>`, `genmedia pricing <id>` | `deepspace integrations invoke fal/get-model --json -y -d '{"model_id":"<id>"}'` |
| `genmedia run <id> --<param> <value>` | `deepspace integrations invoke fal/run-model --json -y -f body.json`, with `{"model_id":"<id>","input":{...},"maxCostUsd":2}` in `body.json` |
| `genmedia status <id> <request_id>` | `deepspace integrations invoke fal/get-result --json -y -d '{"request_id":"<jobId>"}'` |
| `genmedia upload <path>` | No upload step: pass the file inline as a data URI (see below) |
| `--download` | `curl -sL -o <path> "<url from data.output>"` |

`maxCostUsd` is a hold, not a cap: the run is charged fal's actual cost. It must
cover the base cost of what you ask for (image count, duration, resolution). The
default is $2; raise it for long or high-resolution video.

## Quick patterns

### Discover and inspect

```bash
deepspace integrations invoke fal/list-models --json -y -f - <<'JSON'
{"q": "background removal", "limit": 10}
JSON
deepspace integrations invoke fal/get-model --json -y -d '{"model_id":"fal-ai/bria/background/remove"}'
```

### Run, poll and download

```bash
deepspace integrations invoke fal/run-model --json -y -f - <<'JSON'
{"model_id": "openai/gpt-image-2", "input": {"prompt": "a cat on the moon", "image_size": "square_hd", "quality": "medium"}}
JSON
# -> {"ok":true,"data":{"jobId":"<jobId>","status":"IN_QUEUE"}}

deepspace integrations invoke fal/get-result --json -y -d '{"request_id":"<jobId>"}'
# repeat every ~6 s until data.status is COMPLETED (rule 4 has the limits). Media URLs are in data.output,
# e.g. data.output.images[0].url or data.output.video.url

curl -sL -o ./out/cat.png "<data.output.images[0].url>"
```

Several jobs can run at once: submit each, save every `jobId`, then poll them one
by one. The fal URLs in `data.output` are public, so pass them straight into the
next model call instead of re-sending the file.

### Local files

There is no upload command. Put a local image, audio or short video file inline as
a data URI in the URL field the schema asks for, and send the body from a file:

```bash
python3 - <<'EOF'
import base64, json
uri = 'data:image/jpeg;base64,' + base64.b64encode(open('product.jpg', 'rb').read()).decode()
json.dump({'model_id': 'fal-ai/bria/background/remove', 'input': {'image_url': uri}}, open('body.json', 'w'))
EOF
deepspace integrations invoke fal/run-model --json -y --body-file body.json
```

Bodies of a few megabytes work. Shrink large images first (a 1-2K JPEG is plenty
for a reference) and use `--body-file` with a path rather than piping stdin.

### Multi-stage productions

For a reviewed, resumable multi-stage job, use the plan runner described in
[references/production-plans.md](references/production-plans.md). It wraps the
calls above with saved request IDs, downloads and a guard against double
submission.
