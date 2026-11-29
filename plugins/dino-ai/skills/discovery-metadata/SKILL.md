---
name: discovery-metadata
description: Answers questions about a dbt project from the metadata Paradime collects on every Bolt run (models, sources, tests, exposures, metrics, run results, source freshness, ownership, contracts, catalog columns), using the Paradime Discovery API or the Paradime MCP dbt Discovery tools. Use when the user asks "what does this table or column mean", "which models or tests failed", "what is our test coverage", "who owns this model", "how long does this model take to run", "is this source fresh", "what changed since the last run", "which metrics are defined", "is this model public or contracted", or wants the Paradime catalog refreshed. Not for upstream or downstream impact analysis (use lineage-dependencies), not for running SQL on warehouse data (use sql-query), not for tables dbt does not manage (use warehouse-metadata), and not for Bolt schedule or run status (use bolt-pipeline-status).
license: Paradime DinoAI Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# Discovery metadata

Paradime stores the dbt artifacts of every Bolt run (Bolt is Paradime's scheduler for dbt): the
project structure from the manifest, run results, test outcomes, source freshness and warehouse
catalog information. The Discovery API is the GraphQL API that reads that store. This skill
answers questions from it without reading repository files and without querying the warehouse.

## Connect to Paradime

Use the first backend this session has. Never ask for warehouse credentials: Paradime holds the connection.

1. **Paradime MCP tools** (`get_all_models`, `get_mart_models`, `get_all_sources`,
   `get_all_macros`, `get_exposures`, `get_lineage`, `get_model_health`,
   `get_model_performance`, `get_node_details`, `search_catalog`, under any server name): call
   them directly. They are read-only.
2. **Paradime API**: run the kit scripts. `KIT` is the kit root the session hook prints as
   `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above
   this file. `python3 "$KIT/scripts/paradime_api.py" check` must print `"ok": true` and list
   `discovery:read` in `capabilities`. That is the "Discovery API Viewer" capability, chosen
   when the API key is created.
3. Neither works: stop and use the `paradime-setup` skill.

Two preconditions apply to both backends:

- **At least one completed Bolt run.** An environment returns no data until a Bolt run with dbt
  artifacts has completed in it. The MCP tools answer with an error saying no discovery data has
  been ingested. Tell the user to run a Bolt schedule first (`bolt-create-pipeline` skill).
- **The key needs the capability.** A key without `discovery:read` gets the error
  `Either the API key was not provided, or it is invalid` on the `environment` field, even though
  `check` says the key is valid. A key keeps the capabilities it was created with, so the fix is
  a new key with Discovery API Viewer (Settings, API Keys), not an edit.

## Which backend answers what

| Need | MCP tool | Discovery API |
| - | - | - |
| Find an asset by business term | `search_catalog` (`query`, `limit` default 5, at most 25). A dbt result's `key` is its `unique_id` | filter `models` by `database`, `schema`, `identifier` |
| Full details of one node | `get_node_details` (model, source, exposure, test, seed, snapshot or macro) | `DatasetMeaning`, `LatestModelState` |
| List models, marts, sources, macros, exposures | `get_all_models`, `get_mart_models`, `get_all_sources`, `get_all_macros`, `get_exposures` | `AppliedModels`, `SourceFreshness`, `ExposureHealth` |
| Health of one model | `get_model_health` (last run status, test statuses, upstream parents' status and freshness) | `FailedModelsAndTests`, `TestCoverage` |
| Run timings | `get_model_performance` (newest first, optional per-run test results, includes `adapterResponse`) | `ModelHistoricalRuns` |
| Ownership, access, contracts, metrics, groups | not covered by a dedicated tool; try `get_node_details` | `ModelOwnership`, `ModelAccess`, `ContractedModels`, `DefinedMetrics` |

The MCP dbt Discovery tools read the workspace's default Bolt environment only. To read another
environment, use the Discovery API with that environment's slug. The docs name few tool
arguments; follow each tool's own input schema for the rest.

## Workflow (Discovery API)

### 1. Find the environment slug

Every query starts at `environment(slug: ...)`. The slug names one Bolt environment.

1. If the user named an environment, use that.
2. Otherwise try `production`. Older workspaces have a built-in Bolt environment with that slug.
3. If that returns nothing, list the environments. This needs the "Environment admin"
   capability group on the key (`environments:read`):
   ```bash
   python3 "$KIT/scripts/paradime_api.py" graphql \
     --query-file "$KIT/skills/discovery-metadata/references/graphql/ListEnvironments.graphql" \
     --variables '{"type": "SCHEDULER"}'
   ```
   `SCHEDULER` is the type of a Bolt environment. Use the one with `isDefault: true` unless the
   user says otherwise.
4. Without that capability, ask the user for the slug shown in Settings, Environments, or read
   the `environment` of a schedule from the MCP `list_bolt_schedules` tool.

Confirm the slug and learn the project name with `EnvironmentOverview`:

```bash
python3 "$KIT/scripts/paradime_api.py" graphql \
  --query-file "$KIT/skills/discovery-metadata/references/graphql/EnvironmentOverview.graphql" \
  --variables '{"environmentSlug": "production"}'
```

It returns `dbtProjectName`, `adapterType` (the warehouse type, for example `snowflake`),
`applied.lastUpdatedAt` (how old the metadata is, say it in the answer) and `resourceCounts`
(a JSON string with the number of models, sources, tests and so on, which is the size to plan
pagination with).

### 2. Pick `definition` or `applied`

- `definition`: the project as declared in code, parsed from the latest manifest. Use it for
  what exists and how it is configured: access levels, groups and owners, metrics, semantic
  models, saved queries, macros, functions.
- `applied`: the definition joined with the latest execution state. Use it for anything about
  runs: status, timing, errors, test results, source freshness, catalog row counts and column types.

Comparing the two for one model (`ModelDrift`) shows code that is in the repository but has not run yet.

### 3. Pick the query

A unique id is dbt's node identifier, `<resource_type>.<project>.<name>`, for example
`model.demo_sales_project.order_items`, and `source.<project>.<source_name>.<table>` for a
source. Take it from `AppliedModels`, from `search_catalog`, or build it from `dbtProjectName`.

| Question | Query file | Variables besides `environmentSlug` |
| - | - | - |
| Is the environment populated, which warehouse, how many nodes | `EnvironmentOverview` | none |
| How long did each model take to run | `AppliedModels` | `first` |
| Run history and timing of one model | `ModelHistoricalRuns` | `uniqueId`, `lastRunCount` |
| Latest state of every model (status, error, timing, compiled SQL) | `LatestModelState` | `first` |
| Does this model need to run again | `ModelDrift`, then `SourceLoadTimes` | `uniqueId`; then `uniqueIds` |
| Which models and tests failed | `FailedModelsAndTests` | `first` |
| How often does this model fail | `ModelFailureHistory` | `uniqueId`, `lastRunCount` |
| When was the data behind this model last refreshed | `ModelAncestors`, then `AncestorFreshness` | `uniqueId`; then `modelIds`, `sourceIds`, `seedIds`, `snapshotIds` |
| Are the sources fresh | `SourceFreshness` | `first` |
| Test coverage and test status | `TestCoverage` | `first` |
| Contract, constraints, version and column types of public models | `ContractedModels` | `first` |
| What does this table and its columns mean | `DatasetMeaning` | `first` (edit the filter, see below) |
| Model-level lineage | `ModelLineage`, `FullLineage` | `first`; none (use the `lineage-dependencies` skill) |
| Which metrics are defined | `DefinedMetrics` | `first` |
| Who owns this model, how to contact them | `ModelOwnership` | `uniqueId` |
| Which models does a team own | `ModelsByGroup` | `first` (edit the group name) |
| Who can use this model | `ModelAccess`, `PublicModels` | `first` |
| Which dashboards use this data, are they healthy | `ExposureHealth` | `first` |
| How has this model changed over time | `ModelEvolution` | `uniqueId`, `lastRunCount`, `withCatalog` |
| What depends on this source | `SourceDependents` | `uniqueIds` |

Each file is in `references/graphql/` and is copied unchanged from the Discovery API page. Run it with:

```bash
python3 "$KIT/scripts/paradime_api.py" graphql \
  --query-file "$KIT/skills/discovery-metadata/references/graphql/<Name>.graphql" \
  --variables '{"environmentSlug": "production", "first": 100}'
```

Read [references/query-notes.md](references/query-notes.md) when a query needs a filter changed,
when a field's meaning matters to the answer (`lastRunError`, `adapterResponse`, `runId`), or
when you compute test coverage.

`DatasetMeaning` and `ModelsByGroup` carry example values inside the document
(`database: "analytics"`, `schema: "prod"`, `identifier: "customers"`, `group: "finance"`). Copy
the file to a scratch location, change those values to the real ones, and run the copy. Do not
edit the shipped file.

### 4. Paginate

`models`, `sources`, `tests`, `seeds`, `snapshots`, `exposures`, `metrics`, `groups` and the
other list fields are cursor-paginated connections.

- `first` is the page size. The default is 100 and the maximum is 500; a larger value returns 500.
- `after` takes the `pageInfo.endCursor` of the previous page.
- `totalCount` is the number of items on all pages. `first: 0` returns only `totalCount`.

The shipped queries pass `first` only. To read more than one page, work on a copy: add
`$after: String` to the operation's variables, pass `after: $after` next to `first`, and select
`totalCount` and `pageInfo { hasNextPage endCursor }` beside `edges`. Repeat with the returned
`endCursor` until `hasNextPage` is `false`. If you stop early, say how many of `totalCount` you read.

Do not page through everything by reflex. For "which failed" use the filters
(`lastRunStatus: "error"`, `status: "fail"`, `freshnessStatus: "error"`) so one page is enough.

### 5. Answer

- Lead with the answer, then the evidence: names, statuses, times. Give times with their zone.
- State the environment slug and `lastUpdatedAt`, because the answer is as old as the last Bolt run.
- Use `lastRunStatus` to decide that a model failed. `lastRunError` holds the warehouse
  adapter's message for the last execution and can be filled on success (`CREATE VIEW (0 processed)`).
- Summarise long lists: counts first, then the worst items. Offer the full list as a file only if asked.
- `compiledCode` and `rawCode` are long. Select them only when the user asks about the SQL.

## Refresh the catalog (a change, needs consent)

Catalog metadata (row counts, sizes, column types) is collected periodically, and the Catalog
also rebuilds overnight. An on-demand refresh runs `dbt docs generate` on the production
environment, which uses warehouse compute, so show the user what will run and wait for a yes.
Read [references/catalog-refresh.md](references/catalog-refresh.md) for the three ways to do it
(the `refreshCatalog` mutation, `paradime catalog refresh`, the SDK), the "Catalog admin"
capability it needs, and how to follow the refresh.

## Local alternative: the SDK metadata module

With `paradime-io` installed (Python 3.11+), `Paradime(...).metadata` downloads the artifacts of
one named Bolt schedule into a local DuckDB database and answers the same kinds of question,
including custom SQL over the artifacts. It reads the artifacts through the SDK's Bolt client
and not through the Discovery API, so try it when the key lacks Discovery API Viewer (the docs
do not name the capability it needs). Read
[references/sdk-metadata.md](references/sdk-metadata.md) when the user wants that route or wants
SQL over run results.

## Failures

| Symptom | Cause and next step |
| - | - |
| `Either the API key was not provided, or it is invalid` on `environment` | The key lacks `discovery:read`. A new key with Discovery API Viewer is needed, or use the MCP tools or the SDK metadata module |
| `environment` is `null` or lists are empty | Wrong slug, or no completed Bolt run in that environment. Check the slug (step 1), then the runs (`bolt-pipeline-status` skill) |
| MCP tool error about no discovery data ingested | The default Bolt environment has no run with dbt artifacts yet |
| `catalog` is `null`, or `rowCount` and column `type` are missing | Catalog data was not generated for that run. A catalog refresh fills it (needs consent) |
| `lastRunScheduleSlug`, `scheduleSlug` or `freshnessScheduleSlug` is `null` | The run was ingested before the slug was recorded. It fills in when the node runs again |
| A `unique_id` is not found by an MCP tool | The project prefix is wrong. The error lists the candidates; retry with one of them |
| HTTP 429 with `RATE_LIMITED` | Over 1,200 read requests a minute for the key. Wait the `Retry-After` seconds and send it again |
| `VALIDATION_FAILED` about depth, aliases or fields | The query is over a size limit (depth 15, 30 aliases, 500 fields). Split it |
| `Introspection disabled` | The endpoint does not answer `__schema` or `__type`. Use the shipped queries and the docs |
