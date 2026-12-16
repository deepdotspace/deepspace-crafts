# DeepSpace sign-in and plugin execution

Every Fal model call runs through the DeepSpace CLI: `deepspace integrations invoke fal/run-model` starts a run and `fal/get-result` polls it. Usage is billed to the signed-in DeepSpace account at fal's cost, so there is no Fal key to configure, request or store. Each request holds `MAX_COST_USD` (default 3) and settles to the actual cost. Set `DEEPSPACE_CLI` to point at a different CLI executable.

Check the sign-in with `deepspace auth whoami`. If it fails, ask the user to run:

```sh
npm install -g deepspace
deepspace auth login
```

The plugin's `music-video` server is `scripts/mcp.rb`, a Ruby stdio process using standard libraries. It starts before project dependencies are installed. Its tools delegate to `scripts/mv.rb`; Ruby remains the execution layer. Only initialize and execute projects the user trusts: the toolkit intentionally loads the project's Ruby configuration and Rakefile.

## Plugin workflow

1. Use the Ruby CLI to initialize a separate video project and run `setup`. File editing, local analysis, plan writing, and `plan:approve` stay in the CLI/native tools.
2. Use `credential_status` on the `music-video` server. It returns `configured: true/false` for the DeepSpace sign-in. If false, ask the user to run `deepspace auth login`.
3. Run `doctor` through `run_task` (or the CLI) for a complete dependency and sign-in check.
4. After the user approves the plan and the CLI records that approval, run Fal-facing tasks through `run_task`. Translate Rake recipes into `project`, `task`, and string `options` fields:

```json
{
  "project": "/absolute/video-project",
  "task": "gen:ref_base",
  "options": {"RUN": "char-singer-v1"}
}
```

For `audio:transcribe`, use a task such as `audio:transcribe[audio/song.wav,audio/words.json]`. Comma-separated task arguments follow the same Rake rules as the CLI. The tool supports `doctor`, `audio:transcribe`, `media:stems`, `media:upload`, `sfx:gen`, `pipeline:all`, `adopt`, all `gen:*` tasks, and `review:music`. Run other local recipes directly through the Ruby CLI.

5. `run_task` immediately returns `job_id`. Poll `task_status` with `{"job_id":"returned-id"}` until `completed` or `failed`. Check `exit_code`, recent output, and the generated artifacts. Continue the worker journal and wave reviews normally. Up to ten jobs can run concurrently, each with its own task options and subprocess.

The server checks the project's plan approval before starting any supported task except `doctor`, including `media:upload`. It accepts only the documented task names and options; it does not expose an arbitrary shell tool.

`cancel_task` stops the local worker. An already submitted Fal request can still finish and incur charges. Server shutdown also stops local workers. In-memory job IDs do not survive a restart; use the project's saved request receipts to resume the original task, and avoid `NEW_REQUEST=1` unless a new paid request is intended.

## Standalone and developer use

Direct Ruby CLI calls use the same signed-in CLI:

```sh
deepspace auth whoami
ruby .claude/skills/motion-graphics-music-video/scripts/mv.rb --project /absolute/video-project doctor
```
