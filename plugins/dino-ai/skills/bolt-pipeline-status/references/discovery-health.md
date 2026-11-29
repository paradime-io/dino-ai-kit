# dbt health from the Discovery API

Source: `https://docs.paradime.io/developers/graphql-api/api-reference/discovery-api` (Performance and Quality sections). Deeper metadata and lineage questions belong to the `discovery-metadata` and `lineage-dependencies` skills.

## Before querying

- The API key needs the **Discovery API viewer** capability group. `python3 "$KIT/scripts/paradime_api.py" check` lists it as `discovery:read`.
- Discovery data comes from Bolt runs. An environment has data only after at least one completed run in it.
- Every query starts at `environment(slug: ...)`, where the slug is a Bolt environment slug such as `production`. Take it from the user, or from Settings > Environments.
- `applied` is the project joined with its latest execution state (status, timing, test results, freshness). `definition` is the project as declared in code. Health uses `applied`.
- Lists (`models`, `tests`, `sources`) are paged: `first` sets the page size, and every list has `totalCount`. To read further pages, add `pageInfo { hasNextPage endCursor }` and `totalCount` to the list in the query, as the Discovery page describes, and pass `after`.

## Queries shipped with this skill

`Q` is this skill's `references/graphql` folder.

| File | Variables | Read |
| - | - | - |
| `EnvironmentOverview.graphql` | `{"environmentSlug":"production"}` | `dbtProjectName`, `adapterType`, `applied.lastUpdatedAt`, `applied.resourceCounts` (a JSON string of counts per resource type), `applied.packages` |
| `FailedModelsAndTests.graphql` | `{"environmentSlug":"production","first":100}` | Models filtered to `lastRunStatus: "error"` with `executionInfo.lastRunId` and `lastRunError`; tests filtered to `status: "fail"` with `executionInfo.lastRunId` and `lastFailures` |
| `SourceFreshness.graphql` | `{"environmentSlug":"production","first":100}` | Sources that have a freshness check: `sourceName`, `name`, `loader`, and `freshness.freshnessStatus`, `maxLoadedAt`, `maxLoadedAtTimeAgoInS`, `snapshottedAt`, `criteria`, `freshnessRunId` |
| `ModelHistoricalRuns.graphql` | `{"environmentSlug":"production","uniqueId":"model.<project>.<model>","lastRunCount":20}` | One model's recent runs: `runId`, `status`, `executionTime`, `runElapsedTime`, `executeStartedAt`, `executeCompletedAt` |

## Reading the results

- **Use the status, not the error text, to decide failure.** `lastRunError` carries the warehouse adapter's response message for the last execution and can be filled in (for example `CREATE VIEW (0 processed)`) when the run succeeded.
- **Run IDs are Bolt run IDs.** `lastRunId`, `runId` and `freshnessRunId` can be passed to `BoltRunStatus.graphql` or `BoltRunNodeExecutions.graphql` to see the whole run.
- **Freshness status** is `pass`, `warn` or `error`. The docs also allow filtering by outcome, `filter: { freshnessStatus: "error" }`, in place of `freshnessChecked: true`.
- **Stale metadata is itself a finding.** If `applied.lastUpdatedAt` is old, no Bolt run has refreshed the environment since then; say so before reporting models as healthy.
- **Slow models**: `ModelHistoricalRuns` gives `executionTime` per run for one model. Compare the latest against the earlier ones.
- `adapterResponse` is the warehouse's response as dbt recorded it and differs by warehouse. Leave it out of a status report.

## With MCP instead

| Tool | Gives |
| - | - |
| `get_model_health` | A model's last run status, its tests' statuses, and its upstream parents' health |
| `get_all_sources` | Sources with their freshness status, filterable by source name |
| `get_model_performance` | Historical run timings for a model, newest first |

These read the same Bolt run artifacts. They work per model or per source list; there is no single MCP call for "every failing model", so for a project-wide count use the API query, or check the models the user named. Follow each tool's own input schema for arguments.

## When it fails

| Symptom | Meaning |
| - | - |
| `environment` is `null` with `Either the API key was not provided, or it is invalid`, while `check` passes | Seen on a key without `discovery:read`. Report dbt health as unavailable for this key. |
| Empty lists for a valid environment | No completed Bolt run in that environment yet, or the slug is a display name and not the slug |
| `VALIDATION_FAILED` mentioning a limit | The query is over the API's size limits (500 fields, depth 15, 30 aliases). Ask for fewer fields. |
