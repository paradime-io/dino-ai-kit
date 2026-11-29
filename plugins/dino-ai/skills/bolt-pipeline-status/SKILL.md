---
name: bolt-pipeline-status
description: Reports the current state of data pipelines in Paradime Bolt, read-only. Lists which Bolt schedules exist, which are suspended, each one's last run and state, what is running now, what failed and why in one line each, recent run history and durations for one schedule, and dbt model, test and source freshness health from the Discovery API, in one compact table per workspace with failures first. Can cover every workspace in the account. Use when the user asks "what is the status of our pipelines", "did last night's runs pass", "what failed today", "is anything running right now", "which schedules are paused", "how long does the nightly build take", "show the run history", "are our sources fresh", "pipeline health report". Never triggers, retries, cancels or changes anything. Not for diagnosing and fixing one failed run (bolt-fix-pipeline), creating a schedule (bolt-create-pipeline), or exploring dbt metadata and lineage in depth (discovery-metadata, lineage-dependencies).
license: Paradime DinoAI Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# Report the state of Bolt pipelines

Bolt is Paradime's orchestrator. A pipeline is a Bolt **schedule**, identified by a **slug**; each execution is a **run** with a numeric run ID. This skill only reads. It runs no mutation and calls no trigger tool, so it needs no approval step; if the user asks to retry, cancel or change something, switch to `bolt-fix-pipeline` or `bolt-create-pipeline`.

## Connect to Paradime

Use the first backend this session has. Never ask for warehouse credentials: Paradime holds the connection.

1. **Paradime MCP tools** (`list_bolt_schedules`, `get_bolt_run_logs`, `list_workspaces`, `switch_workspace`, `get_model_health`, `get_all_sources`, `get_model_performance`, under any server name): call them directly.
2. **Paradime API**: run the kit scripts. `KIT` is the kit root the session hook prints as `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above this file. `python3 "$KIT/scripts/paradime_api.py" check` must print `"ok": true` and list `bolt:schedules:list` and `bolt:run:status` (both come with the Bolt schedules metadata viewer capability group). dbt health also needs `discovery:read` (the Discovery API viewer group).
3. Neither works: stop and use the `paradime-setup` skill.

`Q` below is `$KIT/skills/bolt-pipeline-status/references/graphql`. Run a file with
`python3 "$KIT/scripts/paradime_api.py" graphql --query-file "$Q/<Name>.graphql" --variables '{...}'`.

**What the MCP tools cannot do.** `list_bolt_schedules` returns each active schedule's configuration (slug, display name, cron, timezone, environment, branch, owner, description, commands) but not its last run, run state, next run, or whether it is suspended. `get_bolt_run_logs` returns the AI-generated failure summary of one run or of the most recent run. There is no MCP tool for run history, durations, or what is running now. With MCP alone, report what those two tools return, mark the other columns "not available through MCP", and say that an API key with the Bolt schedules metadata viewer capability fills them in. If both backends are present, use the API for the table and MCP for the failure summaries.

## 1. Settle the scope

Default to the current workspace and all active schedules. Narrow or widen only if the user asked: one schedule (go to step 5), failures only, dbt health (step 6), or all workspaces (step 7).

## 2. List the schedules

`ListBoltSchedules.graphql` with `{"offset":0,"limit":100,"showInactive":false}`. Add 100 to `offset` and repeat until you have `totalCount` rows. Each row has:

| Field | Meaning |
| - | - |
| `slug`, `name` | Identifier and display name |
| `schedule` | Cron expression, or `OFF` for a schedule with no time trigger |
| `lastRunAt`, `lastRunState` | Start of the last run and its state; both `null` when it has never run |
| `nextRunAt` | Next time-based run; `null` when there is none |
| `source` | `yaml` (defined in the repository) or `ui` (made in Bolt or through the API) |
| `owner`, `gitBranch`, `commands` | Owner email, branch, command list |
| `turboCi`, `deferredSchedule` | Set on Turbo CI (pull request) schedules and on schedules that defer to another run |

`showInactive: true` returns a separate list: schedules no longer in the configuration, such as deleted ones. Leave them out unless the user asks about deleted schedules or old runs.

Run timestamps come back without a UTC offset. Show them as returned and do not convert them to another timezone.

## 3. Find the suspended schedules

`ListSuspendedBoltSchedules.graphql` with `{"offset":0,"limit":100,"showInactive":false,"filter":{"suspended":true}}` returns only the suspended (paused) schedules; every row also carries a `suspended` boolean. This query is the one the `paradime-io` SDK 6.12.0 sends for `list_schedules(suspended=True)`; the `suspended` field and `filter` argument are not on the Bolt API reference page. If the API rejects it, use the documented Administration API listing instead: `Schedules.graphql` with `{"first":100}` returns `isSuspended` for each schedule made in Bolt or through the API (page with `after` while `pageInfo.hasNextPage` is true). It does not list YAML schedules, so mark those as unknown.

A suspended schedule does not run and refuses triggers. Report it as Suspended whatever its last run state was.

## 4. Runs: last, running now, failed and why

The list in step 2 already gives the last run's state and start time. Add detail only where it is needed, so a workspace with many schedules does not cost hundreds of calls:

- **Running now**: for each schedule that is not suspended and has run before, `ListBoltRuns.graphql` with `{"slug":"<slug>","offset":0,"limit":1}`. A newest run whose `state` is `STARTING` or `RUNNING` is running now; report its `id`, `startDttm` and `actor`. With more than about 50 schedules, check only those whose `lastRunAt` is within the last 24 hours (Bolt fails a run that is still going after 24 hours), and say you did.
- **Failed and why**: for each schedule whose `lastRunState` is `ERROR` or `FAILED`, take the newest run's `id` from the same `ListBoltRuns` call, then `BoltRunNodeExecutions.graphql` with `{"runId":<id>}` and keep nodes with `status` `error` or `fail`. The reason line is the first failed node: `<uniqueId>: <first line of message>`, plus "and N more" when there are more. If there are no failed nodes (the failure was outside dbt, or the run is older than the 60 days node results are kept), use `BoltRunStatus.graphql` with `{"runId":<id>}`: name the command with a non-zero `returnCode` and quote the first error line of its `stderr` or `stdout`. Do not paste whole logs.
- **MCP**: call `get_bolt_run_logs` for the run, or for the schedule's most recent run, and compress its summary to one line.

Run states are `STARTING`, `RUNNING`, `SUCCESS`, `ERROR`, `FAILED`, `CANCELED`, `SKIPPED`. Report `ERROR` and `FAILED` as returned; both mean the run did not succeed.

Keep each reason to one line and under about 120 characters. Include the run ID in the row; diagnosis beyond the one line belongs to `bolt-fix-pipeline`.

## 5. History and durations for one schedule

`ListBoltRuns.graphql` with `{"slug":"<slug>","offset":0,"limit":20}`. Runs come newest first; `limit` can go up to 1000 per call and `offset` pages to older runs. For each run: `id`, `state`, `actor` (who or what started it), `startDttm`, `endDttm`, `gitInfo.branch`, `gitInfo.commitHash`, `gitInfo.pullRequestId`, and `parentScheduleRunId`.

Compute duration as `endDttm` minus `startDttm` for finished runs, then report: runs counted and the period they cover, how many succeeded, median and longest duration, and the latest run's duration against the median. Point out a change in pattern (a run of failures starting at one commit, durations climbing) with the run IDs that show it. `BoltScheduleName.graphql` with `{"slug":"<slug>"}` gives the schedule's `latestRunId`, `commands`, `owner`, `schedule` and `source` for the header.

For the time each command took in one run, `BoltRunStatus.graphql` gives every command's `startDttm` and `endDttm`; for the slowest dbt nodes, sort `BoltRunNodeExecutions.graphql` rows by `executionTime`.

## 6. dbt health from the Discovery API

The Discovery API holds what Bolt runs recorded about the dbt project: each model's last run status, test results, and source freshness. Read [references/discovery-health.md](references/discovery-health.md) before running these: it has the variables, the fields to read, and the traps.

- Only where `check` lists `discovery:read`. Without it, say dbt health needs an API key with the Discovery API viewer capability and leave the section out.
- Every query takes a Bolt environment slug, such as `production`. An environment returns data only after at least one completed run.
- `EnvironmentOverview.graphql`: project name, adapter, when metadata was last updated, counts per resource type.
- `FailedModelsAndTests.graphql`: models whose last run errored and tests that failed.
- `SourceFreshness.graphql`: every source with a freshness check and its status (`pass`, `warn`, `error`).
- `ModelHistoricalRuns.graphql`: one model's recent runs and timings.
- **MCP**: `get_model_health` (a model's last run status, test statuses, upstream health), `get_all_sources` (sources with freshness status), `get_model_performance` (a model's run timings, newest first).

## 7. Across all workspaces

`ListAllScheduleNames.graphql` (no variables) returns every schedule in the account with `name`, `slug`, `workspaceName` and `workspaceUid`. It gives names only, not run state. To get state for another workspace, run steps 2 to 4 with `--workspace <workspaceUid>` added to the `paradime_api.py graphql` command.

- That works with an **account API key** (starts with `prdm_cmp_`) that was granted the workspace. A legacy workspace key is bound to one workspace: `check` shows `key_type`. With a workspace key, report full status for its workspace and, for the others, the schedule counts and names from `ListAllScheduleNames`, saying state needs a key for that workspace.
- **MCP**: `list_workspaces`, then `switch_workspace` and `list_bolt_schedules` for each. Switching changes the session's active workspace, so switch back to the original one when done and say which workspace is active.

Produce one table per workspace, in the same format.

## 8. Write the report

Use the format in [references/report-format.md](references/report-format.md): a one-line summary, then one table per workspace with failed schedules first, then running, then suspended, then healthy, then never run. State the time the report was taken and which backend produced it. Leave a column out, with a note, when the backend cannot supply it. Do not add recommendations the user did not ask for.

## When a call fails

| Symptom | Meaning | Do |
| - | - | - |
| Exit code 2 from `paradime_api.py` | Credentials missing or invalid | `paradime-setup` skill |
| `api key does not have capability ...`, code `MISSING_CAPABILITY` | The key lacks that capability | Report the section as unavailable and name the capability group |
| A Discovery query answers `Either the API key was not provided, or it is invalid` while `check` passes | Seen when the key has no `discovery:read` | Same as above |
| An error listing several slugs | The `slug` value was a display name shared by more than one schedule | Use the slug |
| `This Account API key spans workspaces; send the X-Paradime-Workspace ... header` | No workspace selected | Set `PARADIME_WORKSPACE_UID` or pass `--workspace` |
| HTTP 429, `RATE_LIMITED` | Over 1,200 queries a minute for the key | Wait the `retryAfter` seconds, then continue |
