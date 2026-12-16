# Terminal production plans

Read the `genmedia` skill for terminal execution through DeepSpace. Read only the
named production references needed by this brief.
Use current published routing or discover a candidate. Verify exact endpoints,
input schemas, output shape and price units with `fal/get-model` before constructing
inputs. Preserve an explicitly named model. Candidate IDs in the example plans were
checked through DeepSpace on 2026-12-14; availability and price can change.

For terminal agents, copy the invoking skill's `assets/plan.json` into the project.
Replace every `REPLACE_` value with the actual prompt, URL or locale. A local file
can be given as `"file:<path relative to plan.json>"`; the helper sends it inline as
a data URI. Each stage may set `max_cost_usd`, the hold DeepSpace places on the run
(default 5, enough for a 15 s 720p Seedance clip; it must cover the base cost of the stage). Inspect each stage's live
schema and price, then run the shared helper from the installed `genmedia` skill
(locate its installation path; do not assume the current directory):

```sh
python3 /path/to/genmedia/scripts/run_plan.py plan.json --stage hero
python3 /path/to/genmedia/scripts/run_plan.py plan.json --stage hero --execute --state ./production-state
python3 /path/to/genmedia/scripts/run_plan.py plan.json --stage hero --poll --state ./production-state
```

The first command prints a dry run. Use the actual stage ID from the plan.
`--execute` spends on that stage only. The helper records the submission response
and refuses a second submission for the same stage. A stage with `"async": false`
waits for its result and downloads it; `--poll` checks an async stage once and
downloads its output when complete. Files land in `<state>/<stage>-files/`. A run
refused with its hold released (such as a fal rate limit) is retried a few times
and may be executed again; a failed or uncertain submit needs manual
reconciliation, not a blind retry. Copy verified output URLs into later stage
inputs after visual review.

Keep a project manifest with source assets, endpoint, inputs, request ID, output URL,
local file, dimensions/duration, cost estimate, and QA findings for every stage.
Produce only the requested variants within the existing budget. Return observed
failures and missing capabilities; do not substitute a plan for a requested artifact.
