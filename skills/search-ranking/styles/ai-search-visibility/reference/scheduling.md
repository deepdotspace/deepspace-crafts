# Scheduling -- via OS-level cron / launchd

## TL;DR

Recurrence is driven by **the operating system's own scheduler**. The skill ships an installer that detects the OS and writes the right schedule entry:

- **macOS** -> `~/Library/LaunchAgents/com.apify.ai-visibility-tracker.plist`
- **Linux** -> a crontab line tagged `# ai-visibility-tracker`
- **Windows** -> the installer prints a `schtasks` command for the user to run

At fire time, the scheduler invokes `python3 run_snapshot.py --config <abs path>` with the working directory set next to `config.json`. The runner calls the DeepSpace CLI, which uses the login from `deepspace auth login`, so no credential ever lands in the schedule entry itself. DeepSpace does not host schedules; this runs on the user's own machine.

## Installation

From the user's working directory (containing `config.json`):

```bash
bash ${CLAUDE_PLUGIN_ROOT}/reference/scripts/install_cron.sh --cadence daily --hour 9
```

The installer:

1. Validates that `config.json` exists.
2. Validates that the `deepspace` CLI is on PATH and logged in (`deepspace auth whoami`).
3. Resolves absolute paths for `python3`, `run_snapshot.py`, `config.json`, and puts the `deepspace` and `node` directories on the schedule's PATH.
4. Detects the OS via `uname -s` and branches:
   - **macOS** -> writes the plist, `chmod 600`, then `launchctl bootstrap gui/$(id -u) <plist>` (falls back to `launchctl load` on older macOS).
   - **Linux** -> appends a single crontab line `0 H * * * cd <config-dir> && PATH=<deepspace dir>:... python3 <runner> --config <config> >> ~/.ai-visibility-tracker.log 2>&1 # ai-visibility-tracker`. Any prior tagged line is removed first so re-installing is idempotent.
   - **Windows** -> prints a `schtasks /Create` command.
5. Shows the user the exact entry it will write, then asks for confirmation (skip with `--yes`).

## Cron expressions by cadence

| Cadence | Cron expression | When |
|---------|-----------------|------|
| daily   | `0 H * * *`     | every day at H:00 local |
| weekly  | `0 H * * 1`     | every Monday at H:00 local |
| monthly | `0 H 1 * *`     | the 1st of every month at H:00 local |

`H` is the user's chosen hour (0-23, default 9). On macOS, the same cadence maps to `StartCalendarInterval` keys (`Hour`/`Minute` + optional `Weekday`/`Day`).

## Credential handling

The schedule entry contains **no token**. The runner shells out to `deepspace integrations invoke`, which uses the login stored by `deepspace auth login`. Logging in again (or as another account) needs no reinstall.

## Changing cadence

Re-run the installer with the new `--cadence` / `--hour`. It removes the previous entry (by Label on macOS, by the marker comment on Linux) and writes a new one.

## Verifying the schedule

| OS | Verify it's loaded | Tail its log |
|----|---|---|
| macOS | `launchctl list \| grep ai-visibility` | `tail -f ~/Library/Logs/ai-visibility-tracker.log` |
| Linux | `crontab -l` | `tail -f ~/.ai-visibility-tracker.log` |
| Windows | `schtasks /Query /TN "AI Visibility Tracker"` | check Task Scheduler History |

To fire it once now without waiting for the schedule, on macOS:

```bash
launchctl kickstart "gui/$(id -u)/com.apify.ai-visibility-tracker"
```

On Linux there's no direct kickstart -- just run the command from the cron line manually, or invoke `python3 run_snapshot.py --config ./config.json` from the config dir.

## Caveats

- **Machine must be on at fire time.** Both launchd and cron skip a fire if the machine is asleep / off; missed runs are NOT caught up. For a laptop, expect occasional missed mornings.
- **DST.** Cron and `StartCalendarInterval` interpret the hour in local time, so they auto-track DST.
- **No retries.** If the actor run fails (provider outage, network blip), the runner exits non-zero and the next fire is the recovery point. To add retry-on-failure semantics, wrap the runner call in a small bash loop with a sleep between attempts.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `crontab -l` shows the entry but no log lines | cron daemon disabled | `systemctl status cron` (or `cronie`/`crond`); start it |
| `launchctl list` shows the label but no fires | machine was asleep at the scheduled hour | Open the lid + power before 09:00, or move to an always-on host |
| Log says `deepspace: command not found` or a login error | CLI moved or session expired | Run `deepspace auth login`, then re-run `install_cron.sh` so it re-resolves the CLI path |
| Log says `python3: command not found` | macOS reinstalled Homebrew, Python path drifted | Re-run `install_cron.sh` -- it re-resolves `python3` |
| Reports written to `$HOME/reports/` not project folder | cron line missing the leading `cd <config-dir>` | Reinstall via `install_cron.sh` (it always injects the `cd`) |
