# Retry, re-run, cancel and watch a Bolt run

Sources: Retrying a run and Run details (`https://docs.paradime.io/products/bolt/managing-schedules/`), the Bolt API reference, and the Bolt CLI page.
Every operation on this page except the status and log queries changes something or spends warehouse compute: show it to the user and wait for a yes.

## Retry modes

| | Failed commands only | All commands |
| - | - | - |
| Bolt screen | Retry > Retry from failure (default) | Retry > Retry all commands |
| API by run ID | `RetryBoltRun.graphql` `{"scheduleRunId": 15509}` | `RetryAllBoltRun.graphql` `{"scheduleRunId": 15509}` |
| API by schedule (latest run) | `RetryBoltRunFromFailure.graphql` `{"slug": "<slug>"}` | none |
| Paradime CLI | `paradime bolt retry <run_id>` or `paradime bolt schedule retry <slug>` | `paradime bolt retry <run_id> --all` |
| What re-runs | Only the failed commands. The first failing dbt command becomes `dbt retry`, when supported, so only the failed models re-run | Every original command, in order, as the schedule defined them |
| Use when | A transient warehouse error, a flaky test, a single broken model | The fix changed an upstream model or invalidated earlier results and a clean rebuild is needed |

Facts that hold for both:

- A new run is created and its run ID returned. The original run's status, logs and artifacts are unchanged. Retries are not nested: each refers to the original failed run.
- `git clone` and `dbt deps` are never retried as commands, because they run at the start of every run anyway.
- Notifications fire on the new run like on any run.
- Each retried command keeps its original continue-on-error behaviour.
- When `dbt retry` is swapped in, it keeps `--warn-error`, `--profiles-dir`, `--project-dir`, `--target-path`, `--log-path` and `--defer-state` from the failed command. Selection flags are not carried: `dbt retry` picks the nodes from the original run's results.

CLI flags (paradime-io 6.12.0): `--wait` waits for the retry and streams each command's logs, exiting non-zero if the retry does not succeed; `--json` prints the new run ID as JSON.

## When a retry is refused

| Message or case | Meaning | Do |
| - | - | - |
| `Cannot retry a run that is still in progress` | The original run has not finished | Wait for it, or cancel it first if the user agrees |
| `Schedule run has no commands to retry` | Nothing to re-run | Trigger a new run |
| `All commands were successful, nothing to retry` | The run did not fail | Check you have the right run ID |
| Only `git clone` or `dbt deps` failed | Infrastructure commands are not retried | Fix the cause, then trigger the schedule again |
| The schedule has no runs yet (retry by slug) | Nothing to retry | Trigger a new run |
| `This run is a step of a CI/CD chain. Retry it from the Paradime UI or with GitHub's Re-run button, so the steps after it run too.` | The run is a Turbo CI run (from a pull request) or a merge run. These are chain steps and cannot be retried from the API, SDK or CLI | The user clicks Retry on the run page (Retry this step, or Retry the whole chain), or Re-run on the pull request's `Paradime Turbo CI / <schedule name>` check |
| `Run <id> started on <date>, more than 60 days ago; its artifacts are archived. Its failed commands cannot be retried; retry all commands instead.` | Retry from failure needs the run's `run_results.json`, archived after 60 days | Use all commands |

A Turbo CI run can be retried from the screen only while its pull request is open, is not a draft, and is still on the run's commit.

## Starting a new run instead

Use when a retry is refused, when the session has only MCP tools, or when the retry would not pick up the fix.

| Backend | Call |
| - | - |
| API, as configured | `TriggerBoltRun.graphql` `{"slug": "<slug>", "reason": "re-run after fix for run 15509"}` |
| API, one-run command override | `TriggerBoltRunWithCommands.graphql` `{"slug": "<slug>", "commands": ["dbt build --select orders+"]}` |
| MCP, as configured | `trigger_bolt_schedule_run` with `slug`. Returns the new run ID. |
| MCP, override | `trigger_bolt_schedule_run_with_overrides` with `slug` and optional `branch` and `commands`. Offered only to roles that can also create schedules. |
| CLI | `paradime bolt run <slug>` with optional `--command`, `--branch`, `--reason`, `--wait`, `--json` |

Overrides apply to that run only; the schedule is not changed. A run on a branch other than the schedule's own, or a commit not on that branch, does not start the schedules set to run after it. A suspended schedule refuses the trigger. Runs started through MCP are labelled `MCP: Trigger Bolt run` or `MCP: Trigger Bolt run with overrides` in Bolt.

## Watching a run

1. `BoltRunStatus.graphql` `{"runId": <new id>}`: read `state` and each command's `returnCode`. Poll every 20 to 30 seconds while the state is `STARTING` or `RUNNING`. Reads count against the key's limit of 1,200 queries a minute.
2. Live output of the running command: `BoltCommandLogs.graphql` `{"commandId": <id>, "cursor": "0:0"}`. Each response has `lines` (`stream` is `STDOUT` or `STDERR`), a new `cursor` to pass next time, and `finished`. Stop when `finished` is true. Within one batch `STDOUT` lines come before `STDERR` lines.
3. At the end: `SUCCESS` means done. For anything else, run `BoltRunNodeExecutions.graphql` for the new run and compare its failed nodes with the original's: the same node failing means the fix did not work or was not picked up; a different node means the first problem is fixed and a second one is exposed.

The CLI does the same with `--wait`.

## Cancelling a run

`CancelBoltRun.graphql` `{"scheduleRunId": <id>}`, or Cancel Run on the run page. There is no MCP cancel tool and no cancel command in the Paradime CLI.

What a cancel does, from the run details docs:

- dbt commands stop cleanly: Bolt interrupts dbt and gives it up to 60 seconds to cancel the queries it has running in the warehouse. On BigQuery this needs dbt 1.9 or later.
- Other commands stop at once, and no further commands start.
- The run shows Canceled straight away, sends no notifications, and starts no run-after schedules.

Cancel when: the run was started by mistake, or with the wrong commands or branch; it is stuck well past its usual duration; a fix has merged and the in-flight run is known to fail; or it is spending warehouse compute to no purpose. Do not cancel a healthy production run to "start clean": the schedules set to run after it will not start.
