# Lineage Diff: the downstream impact of a pull request

Column-Level Lineage Diff is a Paradime CI check. For a pull request that changes dbt models,
it compares the column-level lineage of the two branches and lists every downstream object the
change touches: dbt models, BI assets (Looker views, explores, looks and dashboards, Tableau,
ThoughtSpot, when those integrations are connected) and, with dbt Mesh, nodes in consumer
projects in other workspaces.

## What it detects, and what it does not

It tracks **structural changes to the SELECT list** of a model:

- a column renamed
- a column removed
- a column added

It does not track:

- changes to `WHERE`, `JOIN`, `GROUP BY` or `ORDER BY`
- a renamed column's use inside `WHERE`, `JOIN`, `GROUP BY` or `ORDER BY` of other models
- a change to how a column is calculated, to null handling, or to a data type

So an empty Lineage Diff report means "no column was added, removed or renamed", not "this pull
request is safe". For a logic change, do the impact analysis in SKILL.md step 4 and say that
every downstream number can change.

## Where the report appears

| Git provider | How it runs | Where to read it |
| - | - | - |
| GitHub | Native, through the Paradime GitHub App. No CI file | A pull request comment, and the `Paradime Lineage Diff` check |
| GitLab | Native, through the GitLab connection (or from a pipeline) | One note on the merge request, updated on each commit, and the `Paradime Lineage Diff` commit status |
| Azure DevOps | An Azure Pipeline asks Paradime for the report and posts it | A pull request comment |
| Bitbucket | A Bitbucket Pipeline asks Paradime for the report and posts it | A pull request comment |

The check shows as pending when Turbo CI (Paradime's Bolt run for a pull request commit) starts.
The first Turbo CI run on the commit that produces a dbt manifest computes the diff, once per
commit. On GitLab the note is posted only if columns changed, and a cancelled Turbo CI run
shows the status as cancelled.

To read an existing report, read the pull request's comments: the Paradime MCP
`read_pull_request` tool returns review and inline comments, or use the git host's own CLI.
Summarise the "dbt nodes impacted" and BI sections, owners first.

## Prerequisites (tell the user which one is missing)

1. Git integration: the Paradime GitHub App with access to the dbt repository, or the GitLab
   connection with the dbt project selected. Azure DevOps and Bitbucket run it from a pipeline.
2. A production warehouse connection with access to the sources and production models.
3. At least one Bolt Turbo CI schedule.
4. For BI impact: the BI tool connected as a Paradime integration.
5. For dbt Mesh impact: each consumer workspace has a Bolt schedule named `paradime_dbt_mesh`
   that runs `dbt compile`, and each consumer's `dbt_loom.config.yml` names the producer project.

If the pull request comment says it could not find a public GitHub email address, the pull
request author has not completed the GitHub user-level OAuth setup in Paradime.

## Generating a report from a Bolt run (SDK)

This triggers report generation in Paradime, so show the user the call and its arguments and
wait for a yes. It needs `pip install paradime-io` (Python 3.11+) and an API key with the
"Bolt schedules admin" capability (the SDK page also accepts "Bolt schedules metadata viewer").
It is a Paradime Bolt plan feature.

You need four things: the ID of a **completed Turbo CI Bolt run** for the pull request's
commit, the pull request number, the pull request author's email, and the changed file paths
(`git diff --name-only <base> <head>`).

```python
import os
from paradime import Paradime

paradime = Paradime(
    api_endpoint=os.environ["PARADIME_API_ENDPOINT"],
    api_secret=os.environ["PARADIME_API_SECRET"],
    workspace_uid=os.environ["PARADIME_WORKSPACE_UID"],
)

report = paradime.lineage_diff.trigger_report_and_wait(
    bolt_run_id=12345,
    pull_request_number=24,
    user_email="author@example.com",
    changed_file_paths=["dbt/models/marts/core/order_items.sql"],
)
print(report.status, report.message)
print(report.result_markdown)
```

| Method | Returns |
| - | - |
| `trigger_report_and_wait(bolt_run_id, pull_request_number, user_email, changed_file_paths, timeout=3600)` | the `Report`, after waiting up to `timeout` seconds |
| `trigger_report(bolt_run_id, pull_request_number, user_email, changed_file_paths)` | the report UUID, immediately |
| `fetch_report(uuid)` | the `Report` for a UUID (a read, no consent needed) |

All arguments are keyword-only. A `Report` has `uuid`, `status` (`AVAILABLE`, `FAILED`,
`IN_PROGRESS`), `message`, `url` (the Bolt schedule that compiled the two branches),
`result_markdown` and `result_json`.

Show the user `result_markdown` trimmed to the impacted nodes. Do not post it to the pull
request unless they ask: posting a comment is a change to the pull request.

## Adding Lineage Diff to a pipeline

For Azure DevOps and Bitbucket (and GitLab without the connection), the pipeline has two jobs:
one triggers the Turbo CI Bolt schedule and waits for it, the second calls
`trigger_report_and_wait` with that run ID and posts `result_markdown` as a comment. Copy the
pipeline file from the provider's page instead of writing one from memory:

- https://docs.paradime.io/products/bolt/ci-cd/lineage-diff/azure-devops
- https://docs.paradime.io/products/bolt/ci-cd/lineage-diff/bitbucket
- https://docs.paradime.io/products/bolt/ci-cd/lineage-diff/gitlab

The pipeline reads `PARADIME_API_ENDPOINT`, `PARADIME_API_SECRET` and `PARADIME_WORKSPACE_UID`
from the CI system's secret variables. Never write their values into the pipeline file.
