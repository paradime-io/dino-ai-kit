# Pipeline status report format

One format for every backend, so reports can be compared from day to day. Plain markdown, no emoji, no colour words.

## Layout

1. **Header line**: `Bolt pipeline status: <workspace name or UID> at <time the data was read>, via <Paradime API | Paradime MCP>`.
2. **Summary line**: counts only. `N schedules: A failed, B running, C suspended, D succeeded, E never run.`
3. **Schedule table**, one per workspace, rows in this order:
   1. Failed: last run state `ERROR` or `FAILED`, newest failure first
   2. Running: newest run is `STARTING` or `RUNNING`
   3. Suspended
   4. Other end states: `CANCELED`, `SKIPPED`
   5. Succeeded, most recent first
   6. Never run
4. **dbt health** block, only when the Discovery API or the MCP discovery tools were used.
5. **Not included** line, only when something was left out: which columns or sections, and the capability or backend that would supply them.

A schedule appears in one group only. Suspended wins over its last run state, except that a suspended schedule whose last run failed is listed under Suspended with the failure in the Detail column.

## Schedule table

| Column | Content | Source |
| - | - | - |
| Schedule | Display name, then the slug in backticks when it differs | `name`, `slug` |
| State | `Failed`, `Running`, `Suspended`, `Canceled`, `Skipped`, `Succeeded`, `Never run` | `lastRunState`, the newest run's `state`, `suspended` |
| Last run | Start time as returned, and the run ID | `lastRunAt`, run `id` |
| Duration | `endDttm` minus `startDttm` of the last finished run, as `4m 12s` | `ListBoltRuns` |
| Trigger | The cron expression; `off` when `schedule` is `OFF`; add `Turbo CI` when `turboCi` is set | `schedule`, `turboCi` |
| Next run | As returned, or a dash | `nextRunAt` |
| Detail | Failed: the one-line reason. Running: started when and by whom. Otherwise empty | step 4 of the skill |

Drop Duration and Next run when the user asked a narrow question ("what failed?"). Keep Schedule, State, Last run and Detail always.

Example:

```markdown
Bolt pipeline status: Analytics at 2026-11-29 16:05 (times as returned by the API), via Paradime API

12 schedules: 2 failed, 1 running, 1 suspended, 7 succeeded, 1 never run.

| Schedule | State | Last run | Duration | Trigger | Next run | Detail |
| - | - | - | - | - | - | - |
| Nightly build `nightly-build-a1b2c3` | Failed | 2026-11-29 01:00, run 15509 | 6m 40s | `0 1 * * *` | 2026-11-30 01:00 | `dbt build`: model.jaffle_shop.orders: Database Error, invalid identifier 'ORDER_TS'; and 3 more |
| Source checks `source-checks` | Failed | 2026-11-29 08:00, run 15531 | 0m 31s | `0 8 * * *` | 2026-11-30 08:00 | `dbt source freshness`: source.jaffle_shop.raw.payments stale |
| Hourly marts `hourly-marts` | Running | 2026-11-29 16:00, run 15560 | - | `0 * * * *` | 2026-11-29 17:00 | started 16:00 by Scheduler |
| Finance month end `finance-month-end` | Suspended | 2026-10-31 02:00, run 14870 | 22m 03s | `0 2 1 * *` | - | |
| Marketing daily `marketing-daily-w1x2y3` | Succeeded | 2026-11-29 06:00, run 15522 | 4m 12s | `0 6 * * *` | 2026-11-30 06:00 | |
| Backfill helper `backfill-helper` | Never run | - | - | off | - | |
```

With MCP only, the table shrinks to the columns `list_bolt_schedules` supplies (Schedule, Trigger with timezone, Environment, Branch, Owner), followed by the failure summaries `get_bolt_run_logs` returned, one line per schedule checked, and the Not included line.

## One schedule's history

Header: `<name> (<slug>): <cron or off>, owner <owner>, commands: <commands joined with "; ">`.

Summary: `Last N runs, <oldest start> to <newest start>: S succeeded, F failed. Median duration X, longest Y (run <id>). Latest run Z.`

| Column | Content |
| - | - |
| Run | Run ID |
| State | As returned |
| Started | `startDttm` as returned |
| Duration | `endDttm` minus `startDttm`; a dash while running |
| Started by | `actor` |
| Branch and commit | `gitInfo.branch` and the first 7 characters of `gitInfo.commitHash`; the pull request number when set |

Newest first. Show at most 20 rows; when more were read, summarise them and show the 20 newest. Add one line under the table when the runs show a pattern, naming the run IDs: for example, every run since run 15480 failed and that is the first run on commit `4be1c0d`.

## dbt health block

```markdown
dbt health, environment `production` (metadata updated 2026-11-29 02:14):
- Models: 24 total, 2 errored on their last run: `orders` (run 15509), `order_items` (run 15509)
- Tests: 38 total, 3 failing: `not_null_orders_order_id` (3 failing rows), ...
- Sources: 4 with a freshness check: 3 pass, 1 error: `raw.payments`, last loaded 2026-11-27 23:10
```

List at most 10 names per line, then "and N more". Run IDs here are Bolt run IDs, so they match the schedule table.

## Across workspaces

One header, summary and table per workspace, in the order: workspaces with failures first, then by name. Before them, one account line: `W workspaces, N schedules: A failed, B running, C suspended.` For a workspace whose state could not be read, print its name, the number of schedules from `ListAllScheduleNames`, and why state is missing.
