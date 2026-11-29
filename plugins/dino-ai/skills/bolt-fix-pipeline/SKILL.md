---
name: bolt-fix-pipeline
description: Diagnoses and fixes a broken Paradime Bolt pipeline (a Bolt schedule whose run failed). Finds the failed run, reads its status, commands, the failing command's logs, the failed dbt models and tests, and the AI failure summary; classifies the cause (dbt compile or SQL error, test failure, source freshness, warehouse permission or credentials, git or branch, timeout, dependency); fixes it in the dbt project locally or through a DinoAI agent that opens a pull request; then retries the run after the user approves and watches it to the end. Also covers Fix with DinoAI, self-healing, and when to cancel a run. Use when the user says "the nightly run failed", "why did Bolt fail", "fix the pipeline", "debug this run", "run 15509 errored", "retry the failed run", "rerun from failure", "the dbt job is broken", "cancel the run", "a test is failing in production". Not for creating a schedule (bolt-create-pipeline) or a read-only overview of all pipelines (bolt-pipeline-status).
license: Paradime DinoAI Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# Fix a broken Bolt pipeline

Bolt is Paradime's orchestrator. A pipeline is a Bolt **schedule**, identified by a **slug**; each execution is a **run** with a numeric run ID; a run executes **commands** in order (Bolt adds `git clone` and `dbt deps` at the start of every run), and each dbt command produces **node results**: one row per model, test, seed or snapshot.

## Connect to Paradime

Use the first backend this session has. Never ask for warehouse credentials: Paradime holds the connection.

1. **Paradime MCP tools** (`list_bolt_schedules`, `get_bolt_run_logs`, `trigger_bolt_schedule_run`, `trigger_bolt_schedule_run_with_overrides`, `read_file`, `ripgrep_search`, under any server name): call them directly.
2. **Paradime API**: run the kit scripts. `KIT` is the kit root the session hook prints as `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above this file. `python3 "$KIT/scripts/paradime_api.py" check` must print `"ok": true` and list `bolt:schedules:list` and `bolt:run:status`. Retrying, triggering and cancelling need a key made with the **Bolt schedules admin** capability group.
3. Neither works: stop and use the `paradime-setup` skill.

`Q` below is `$KIT/skills/bolt-fix-pipeline/references/graphql`. Run a file with
`python3 "$KIT/scripts/paradime_api.py" graphql --query-file "$Q/<Name>.graphql" --variables '{...}'`.

**What the MCP tools cannot do.** `get_bolt_run_logs` returns AI-generated failure summaries for a given run or the most recent run, not the raw command logs. There is no MCP tool for run status, run history, dbt node results, artifacts, retry from failure, or cancel. With MCP alone: diagnose from the summary and the repository, re-run with a trigger tool (a full new run, not a retry), and send the user to the Bolt run page for the rest. Use the API for anything in that list when a key is available. For tool arguments beyond `slug`, `branch` and `commands`, follow the tool's own input schema.

## 1. Find the failed run

Get a schedule slug or a run ID from the user. If they gave a display name, resolve it: `list_bolt_schedules`, or `ListBoltSchedules.graphql` with `{"offset":0,"limit":100,"showInactive":false}` (each row has `slug`, `name`, `lastRunState`, `lastRunAt`). If two schedules share a name, ask which.

- **Latest run of a schedule**: `ListBoltRuns.graphql` with `{"slug":"<slug>","offset":0,"limit":10}`. Runs come newest first with `id`, `state`, `actor`, `startDttm`, `endDttm`, `gitInfo`. Take the newest run whose `state` is `ERROR` or `FAILED`. If a newer run already succeeded, say so and ask whether there is still something to fix.
- **Only the newest run's ID**: `BoltScheduleName.graphql` with `{"slug":"<slug>"}` returns `latestRunId` with the schedule's `commands`, `schedule` and `source`.
- **A run ID**: go straight to step 2.
- **MCP only**: call `get_bolt_run_logs` for the run ID, or for the schedule's most recent run.

Run states are `STARTING`, `RUNNING`, `SUCCESS`, `ERROR`, `FAILED`, `CANCELED`, `SKIPPED`. If the newest run is still `STARTING` or `RUNNING`, there is nothing to retry yet: wait, or see "When to cancel".

## 2. Collect the evidence

Work from specific to general, and save large output to a file instead of pasting it into the conversation: command logs can be thousands of lines.

1. **Status and commands**: `BoltRunStatus.graphql` with `{"runId":<id>}`. For each command read `command`, `returnCode`, `startDttm`, `endDttm`. The failing command is the one with a non-zero `returnCode` and an error in its `stdout` or `stderr`; commands after it did not run unless continue-on-error is set. Note whether it is one of yours or an infrastructure command (`git clone`, `dbt deps`).
2. **Failing command's logs**: they are the `stdout` and `stderr` of that command in the same response. Search them for `Error`, `ERROR`, `FAIL`, `WARN` and the summary line near the end rather than reading top to bottom.
3. **Failed dbt nodes**: `BoltRunNodeExecutions.graphql` with `{"runId":<id>}`. Keep the nodes whose `status` is `error` or `fail`; each has `uniqueId`, `resourceType`, `message`, `failures`, `executionTime`, and `commandId` (matches the command `id` from step 1). While `pageInfo.hasNextPage` is true, call again with `"after":"<endCursor>"`. Results are kept 60 days; an older run returns no rows.
4. **AI failure summary**: when the MCP `get_bolt_run_logs` tool is available, call it for the run. Treat it as a starting hypothesis and check it against 1 to 3.
5. **Only if needed**: the compiled SQL and the debug log. `BoltCommand.graphql` with `{"commandId":<id>}` lists `resources` (`target/compiled/...`, `target/run_results.json`, `logs/dbt.log`). Pass a resource `id` to `BoltResourceUrl.graphql` as `{"resourceId":<id>}` and check `ok` before downloading from `url`: artifacts are archived 60 days after the run starts.

Also record the run's `gitInfo.branch` and `gitInfo.commitHash`: the fix must start from the code the run used.

## 3. Classify the failure

Read [references/failure-classes.md](references/failure-classes.md) to match the evidence to a class and its fix. The classes: dbt compile or parse error, SQL or database error in a model, test failure, source freshness, warehouse permission or credentials, git or branch, timeout or resources, dependency (packages, upstream schedule, deferral), and trigger or API errors.

Fix the first failure, not every symptom: one broken model makes its downstream models skip and their tests fail.

Tell the user, before changing anything: the run ID and schedule, the failing command, the failed node or nodes, the error text in one or two lines, the class, and what you propose. Some classes are not code problems (expired credentials, a missing grant, late source data, a Git provider outage): for those the fix is an action by the user or their data platform owner, and the retry comes after it.

## 4. Fix the cause

**The repository is checked out locally**

1. Check out the schedule's branch at or after the run's commit and create a fix branch.
2. Make the smallest change that removes the cause. For a test failure, decide with the user whether the data or the test is wrong before touching either.
3. If dbt runs locally, compile or build the changed nodes to check the change. Otherwise say it is unverified.
4. Show the diff. Commit, push and open a pull request only when the user tells you to.

**No local checkout**

Hand the fix to a DinoAI agent, which works in a checkout inside the workspace with the warehouse connection and opens a pull request. Starting an agent spends credits, so show the message and get a yes first.

```bash
python3 "$KIT/scripts/dino_agent.py" run --base-branch "<run's branch>" \
  --message "Bolt run <run id> of schedule <slug> failed on command '<command>'. Failed node: <uniqueId>. Error: <message>. Diagnosis: <one line>. Make the smallest fix, do not change unrelated files, and open a pull request. Reply with the pull request link and what you changed."
```

It needs the DinoAI agent API capability on the key. With MCP, use the server's agent-session tools instead, or read the code with `read_file` and `ripgrep_search` and give the user the exact change to make; the MCP tools cannot write a file. The `dinoai-agents` skill covers agent sessions in detail.

The fix reaches the pipeline only when it is merged into the schedule's git branch. A pull request is never merged for the user.

The in-product equivalents are the **Fix with DinoAI** button on a failed run and per-schedule **self-healing**. Read [references/in-product-fixes.md](references/in-product-fixes.md) when the user asks about them, when a self-healing session may already have opened a pull request for this failure, or when the user would rather click than have you run an agent.

## 5. Retry, after approval

A retry creates a new run with its own run ID; the original run is unchanged. Choose the mode from the docs' rule:

| Mode | Re-runs | Use when | API file and variables |
| - | - | - | - |
| Failed commands only | Only the failed commands; the first failed dbt command becomes `dbt retry`, so only failed models re-run | Transient warehouse error, flaky test, one broken model | `RetryBoltRun.graphql` `{"scheduleRunId":<id>}`, or `RetryBoltRunFromFailure.graphql` `{"slug":"<slug>"}` for the schedule's latest run |
| All commands | Every original command, in order | The fix changed an upstream model or made earlier results invalid; or the run is older than 60 days | `RetryAllBoltRun.graphql` `{"scheduleRunId":<id>}` |
| New run | The schedule as configured | Only `git clone` or `dbt deps` failed; MCP-only sessions | `TriggerBoltRun.graphql` `{"slug":"<slug>","reason":"<why>"}`, or MCP `trigger_bolt_schedule_run` |

Show the user the exact operation and variables, what will re-run, and that it uses warehouse compute and sends the schedule's notifications. Run it only after a yes. Read [references/retry-cancel-watch.md](references/retry-cancel-watch.md) for the refusal messages, the runs that cannot be retried from code (Turbo CI and merge runs), the CLI equivalents, and what cancel does.

After a code fix, confirm the new run picked it up: its `gitInfo.commitHash` in `ListBoltRuns.graphql` should be the merged commit. If it is not, trigger a new run instead of retrying.

## 6. Watch the retry to the end

1. Poll `BoltRunStatus.graphql` with the new run ID every 20 to 30 seconds while `state` is `STARTING` or `RUNNING`.
2. To follow a running command, poll `BoltCommandLogs.graphql` with `{"commandId":<id>,"cursor":"0:0"}`, then pass back the returned `cursor` each time until `finished` is true.
3. `SUCCESS`: report the new run ID, what was fixed, and the duration. Any other end state: collect evidence for the new run (step 2) and tell the user what failed this time. Do not retry again without asking.
4. With MCP only there is no status tool: give the user the new run ID, ask them to watch the run in Bolt, and call `get_bolt_run_logs` for it once they say it has finished.

Bolt marks a run failed if it is still going after 24 hours.

## When to cancel a run

Cancel only when the user asks or agrees, and show them the run ID first. Reasons: the run was started by mistake or with the wrong commands or branch; it is stuck far past its normal duration; a fix has merged and the in-flight run will fail anyway; it is spending warehouse compute for nothing. `CancelBoltRun.graphql` with `{"scheduleRunId":<id>}`, or **Cancel Run** on the run page. A cancelled run shows Canceled at once, sends no notifications, and does not start the schedules set to run after it. MCP has no cancel tool.
