---
name: error-handling
description: Common failure modes when calling image models through the DeepSpace CLI (not logged in, HTTP 429 rate limits, content-policy refusals, malformed responses) and the diagnostic exit messages generate.py emits. Documents the retry policy (paid calls retry only on 429 rate limits, up to 4 times with 15s/30s/60s/90s backoff; the free fal poll also retries 503/504/timeouts; auth errors and refusals fail fast). Loaded by the parent SKILL.md's Execution Procedure Step 5 on non-ok results and on response-shape anomalies.
---

# Error Handling

How `scripts/generate.py` reports failures and what the caller should do.

## Execution Procedure

```
invoke(target, body) → data | exit

result = deepspace integrations invoke <target> -f - --json -y   (body on stdin)
if result.ok:                         return result.data
if auth / login error:                exit 1 with "DeepSpace auth error … Run: deepspace auth login"
if error mentions 429 / Rate limit   (or, for the free fal/get-result poll only, 503 / 504 / timed out):
    retry after 15s, 30s, 60s, 90s; then exit 1 with the last error
else:                                 exit 1 with f"{target} failed: {error[:600]}"
```

```
classify_response_error(model, data) → exit

nano-banana-3 text-only: no data.base64Images
    exit 1 with "No image in Gemini response (likely a content refusal): <text>"
gpt-image-2 text-only:   no data.images
    exit 1 with "OpenAI response had no images: <data>"
fal edit runs:           status FAILED / ERROR, or COMPLETED with no output.images
    exit 1 with "fal run failed: <data>" / "fal returned no images: <data>"
```

## Failure Modes

| Error | Cause | Skill behaviour | Recommended caller action |
|---|---|---|---|
| **DeepSpace auth error / CLI not found** | CLI missing or not logged in | exit 1 immediately — **never retried** | Ask the user to run `npm install -g deepspace` and `deepspace auth login`. |
| **HTTP 429** | Provider rate limit (fal is the usual one under load) | retry up to 4 times with 15s/30s/60s/90s backoff; no charge for the rejected attempt | If still failing, wait a few minutes and re-run, or use the text-only path (no reference image) which does not go through fal. |
| **HTTP 503 / 504 / timeout** | Upstream busy or slow | paid calls: exit 1, **not resubmitted** (the job may already be running and billed); fal polls: retried | Check the printed fal job later, or retry by hand once you know the first call did not run. |
| **`No image in Gemini response`** | Nano Banana returned text only (content-policy refusal, or model degraded) | exit 1 with the returned text — **never retried** | Adjust the prompt (faces, brands, copyrighted entities are common triggers) or use `gpt-image-2`. |
| **`fal run failed` / `fal returned no images`** | The edit model rejected the input or the run errored | exit 1 with the result — **never retried** | Check the reference image opens and is a normal JPEG/PNG; rephrase the prompt. |
| **Other upstream error (e.g. provider 401)** | Provider-side problem on the DeepSpace platform | exit 1 with the error text | Not fixable by the user; retry later or switch model. |

## Retry Policy

- Paid calls (Gemini generation, fal run start) retry **up to 4 times** only on HTTP 429 / rate-limit refusals, waiting 15s, 30s, 60s, then 90s. The free fal poll also retries 503, 504 and timeouts.
- A fal job is polled for at most 10 minutes; FAILED, ERROR and CANCELLED are final. On timeout the script prints the job id and exits without resubmitting.
- **Never retried**: auth failures, content-policy refusals, malformed response shapes.
- After retries are exhausted (or for non-retryable errors), the script exits non-zero with a diagnostic on stderr. The caller decides whether to swap models, adjust the prompt, or surface the error to the user.

## Credentials

The script holds no keys. It shells out to the DeepSpace CLI, which uses the user's own login. Never ask the user to paste a key into chat.
