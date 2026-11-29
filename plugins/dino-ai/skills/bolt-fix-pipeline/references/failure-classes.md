# Failure classes for a Bolt run

Match the evidence from step 2 of the skill to one class. Paradime-specific behaviour comes from the Bolt docs and the error pages
`https://docs.paradime.io/get-help/error-list/bolt-run-errors` and `https://docs.paradime.io/get-help/error-list/bolt-api-and-schedule-trigger-errors`.
The dbt error wording is dbt's own and varies by dbt version and warehouse; read the actual log line, do not pattern-match on these names alone.

First question: which command failed?

- `git clone` failed: class 6.
- `dbt deps` failed: class 8.
- A dbt command failed before any node ran (no node results for that command): class 1 or 5.
- A dbt command failed with node results: look at the failed nodes. `resourceType` `model`, `seed` or `snapshot` with `status` `error`: class 2 or 5. `resourceType` `test` with `status` `fail`: class 3.
- `dbt source freshness` failed: class 4.
- No run exists, or the trigger was refused: class 9.

## 1. dbt compile or parse error

**Evidence**: `Compilation Error` or a parsing error in the command's output; few or no node results. Typical causes: a `ref()` or `source()` to something that does not exist, a Jinja or YAML syntax error, a missing macro, an invalid selector.

**Fix**: in the dbt project. Correct the reference, macro or YAML on the run's branch.

**Documented special case: `dbt found two macros named "..." in the project "..."`** where both paths are the same file and the same command passes in the Code IDE. This is a partial-parsing bug in dbt 1.9 and earlier, hit after changing or removing a macro's entry under `macros:` in a YAML file when its `.sql` file defines more than one macro. Each schedule starts from the saved parse of its own previous run, and a run that fails to parse saves no new one, so every later run fails the same way. To unblock, do one of:

- In Workspace Settings > Environments, open the Bolt environment and switch off dbt partial parsing.
- Add `--no-partial-parse` to the schedule's dbt commands for one run. With the API or CLI this can be a one-run command override; with MCP, `trigger_bolt_schedule_run_with_overrides` with `commands`. That run saves a fresh parse.

To stop it returning: give each macro that has an entry under `macros:` its own `.sql` file, or move the environment to dbt 1.10 or later.

## 2. SQL or database error in a model

**Evidence**: a node with `status` `error`; `message` carries the warehouse's error (invalid identifier, column not found, type mismatch, division by zero, duplicate rows on a merge key, object does not exist).

**Fix**: read the model and, if needed, its compiled SQL from the run's artifacts (`target/compiled/...` or `target/run/...`). Usual causes: an upstream column was renamed or dropped, a source table changed shape, a type changed, an incremental model's schema drifted. Fix the model, or the upstream model that changed. If an upstream source changed, check the source table through the `sql-query` or `warehouse-metadata` skill before editing.

Downstream models of a failed model are skipped; fix the first one in dependency order.

## 3. Test failure

**Evidence**: nodes with `resourceType` `test`, `status` `fail`, `failures` greater than 0, and a `message` such as `Got 3 results, configured to fail if != 0`.

**Decide first**: is the data wrong or the test wrong? Ask the user if it is not obvious.

- Data wrong: find where the bad rows enter (the compiled test SQL under `target/compiled/.../<test>.sql` returns them) and fix the model or the upstream load.
- Test wrong or too strict: change the test, its accepted values, or its severity, with the user's agreement. Do not weaken a test just to make a run pass.

A test failure fails its command, and by default the commands after it are skipped. If the schedule should keep going past test failures, that is the schedule's continue-on-error setting (per command or for the whole schedule), a schedule change the user must approve.

## 4. Source freshness

**Evidence**: `dbt source freshness` (or `dbt freshness` on dbt v2) fails, or sources report stale or error. In Bolt the run's Source freshness tab shows each source as OK, Warning, Stale or Error.

**Fix**: usually not in the dbt project. The upstream load (Fivetran, Airbyte, a custom loader) is late or broken: tell the user which sources are stale and since when. Change the freshness thresholds in the source YAML only if the user agrees the expectation was wrong.

Bolt behaviour to know: if a freshness command errors and the next command selects `source_status:fresher`, that next command still runs. Once the source has loaded, retry.

## 5. Warehouse permission or credentials

**Evidence**: the first dbt command fails for every node or before any node; the output mentions authentication, login, an expired or invalid key or token, a role, insufficient privileges, access denied, or an object or warehouse that "does not exist or not authorized".

**Fix**: not a code change. The Bolt environment's warehouse connection is managed in Paradime settings (the Scheduler Environment connection), and grants are managed in the warehouse. Tell the user exactly which object or credential the error names and which environment the schedule uses. Never ask for the credentials. After they fix the connection or the grant, retry the failed commands.

Related: dbt, Elementary, Lightdash and MetricFlow commands need a warehouse connection on the schedule's environment; a schedule on an environment without one does not deploy. `--target <name>` in a command points it at a connection other than the environment's default, so check the target named in the failing command.

## 6. Git or branch

**Evidence**: the `git clone` command failed; or the run built unexpected code.

- **Clone failed**: the Git provider is down or Paradime lost access to the repository. Bolt sends a "Can't clone repository" system alert if the workspace has system alert recipients. The user restores access (the Git connection in Paradime settings); then trigger the schedule again. A retry is refused when only infrastructure commands failed.
- **Branch does not exist or was renamed**: the schedule's `git_branch` points at a missing branch. Fix the schedule's branch (YAML or Bolt screen), or restore the branch.
- **Wrong code ran**: check the run's `gitInfo`. A run triggered with a custom branch, or a commit not on the schedule's own branch, shows a Branch override pill on the run page and does not start the schedules set to run after it.
- **YAML schedules stopped**: if the branch schedules are deployed from no longer exists, the deploy fails and Bolt stops the YAML schedules until a later deploy succeeds.

## 7. Timeout or resources

**Evidence** and the documented system alerts:

| Alert | Meaning |
| - | - |
| Schedule run timed out | The run was still going after 24 hours; Bolt marks it failed. The warehouse may be out of resources or unavailable. |
| Schedule run out of memory | The run used more memory than its environment allows, for example a dbt macro loading too much data into memory. |
| Run system error | A step outside the commands failed, such as checking out the branch, storing logs or sending notifications. The alert shows the error. |

An `sla` notification is different: it fires while a run is still going past the schedule's SLA threshold and does not fail the run.

**Fix**: find the slow node. In the node results sort by `executionTime`; compare with earlier runs of the same schedule (`ListBoltRuns.graphql` gives start and end times). Then fix the model (incremental logic, a missing filter, a cross join), raise warehouse capacity, or split the schedule. A warehouse statement timeout shows up as a class 2 error on one node.

## 8. Dependency

- **Packages**: `dbt deps` failed. A package version, a private package's access, or the package hub is the cause. Fix `packages.yml` or `dependencies.yml`, or the access. Retry is refused when only `dbt deps` failed; trigger the schedule again.
- **Upstream schedule**: a schedule set to run after another did not start. Documented reasons: the parent run was on a branch or commit other than the parent's own branch; the parent run was a Turbo CI run; the parent run was cancelled; the parent's outcome is not in the configured list (passed, failed); the schedule named in `run_after` is not a deployed schedule in this workspace, which the deploy reports as `schedule_trigger references schedule '...', which is not one of your schedule names`.
- **Deferral**: the first dbt command's log starts with a warning that reads `Defer skipped: the latest manifest of <target> comes from a run on <date>, more than 60 days ago ...`. The run went ahead without defer, so state selectors such as `state:modified+` behaved differently. Run the deferred-to schedule so it writes a new manifest, or point the deferral at a schedule or environment that runs regularly. A schedule and the environment it defers to must be on the same dbt version, or the schedule shows an error.
- **Upstream model in another run**: the model reads a table another schedule builds, and that schedule failed or ran later. Fix or run that schedule first; the `lineage-dependencies` skill finds what feeds a model.

## 9. The run never started (trigger and API errors)

| Message | Cause | Fix |
| - | - | - |
| `Schedule name ('...') does not exist in database` | The caller passed a display name where a slug is expected | Replace it with the schedule's slug in the script or CI variable |
| `Schedule '...' is suspended and cannot be triggered` | The schedule is paused | Resume it in Bolt (or the user approves an unsuspend through the API or CLI), then trigger again |
| An error listing several slugs | Two or more schedules share the display name passed in `slug` | Pass the slug |
| New slug not accepted right after creation | About 10 seconds pass before a new schedule can be triggered | Wait and try again |

If the schedule exists and is active but nothing ran at its cron time, check that it is not suspended, that its `schedule` is not `OFF`, and, for a YAML schedule, that the last deploy did not skip it ("Can't deploy schedules" system alert).
