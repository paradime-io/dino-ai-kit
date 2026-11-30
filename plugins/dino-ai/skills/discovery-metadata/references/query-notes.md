# Discovery API query notes

Field meanings, filters and recipes for the queries in `references/graphql/`. Everything here
comes from the Discovery API page (https://docs.paradime.io/developers/graphql-api/api-reference/discovery-api).
The endpoint does not answer introspection, so do not add a field or filter that is not listed
here or shown in a shipped query.

## Filters the docs show

| Connection | Filter | Values |
| - | - | - |
| `models` | `uniqueId: "<id>"` | one node |
| `models`, `sources`, `seeds`, `snapshots` | `uniqueIds: [..]` | several nodes |
| `models` | `database`, `schema`, `identifier` | the warehouse location of the table or view |
| `models` | `lastRunStatus: "error"` | models whose latest run failed |
| `models` | `access: "public"` | access is `public`, `protected` or `private` |
| `models` (definition) | `group: "<group name>"` | models owned by one group |
| `tests` | `status: "fail"` | tests that failed in their latest execution |
| `sources` | `freshnessChecked: true` | sources that have a freshness check |
| `sources` | `freshnessStatus: "error"` | accepted values `pass`, `warn`, `error` |
| `exposures` | `exposureType: "dashboard"` | accepted values `dashboard`, `notebook`, `analysis`, `ml`, `application` |

Other arguments shown: `ancestors(types: ["model", "source", "seed", "snapshot"])` limits the
resource types returned, and `modelHistoricalRuns(uniqueId:, lastRunCount:, withCatalog:)`. A
model's history can also be looked up by `identifier` (the model's alias) in place of `uniqueId`.

The `definition` state also has `semanticModels`, `savedQueries`, `macros` and `functions`
connections with the same shape as `metrics`.

## Fields that are easy to misread

- **`executionInfo.lastRunStatus`** decides whether the last run failed. `lastRunError` is the
  warehouse adapter's response message and can be filled when the run succeeded.
- **`runId`, `lastRunId`, `lastSuccessRunId`, `freshnessRunId`** are Paradime Bolt run IDs. Pass
  one to the Bolt API (`boltRunStatus`) or to the `bolt-pipeline-status` skill to see the whole run.
- **`lastRunScheduleSlug`, `lastSuccessScheduleSlug`, `scheduleSlug`, `freshnessScheduleSlug`**
  name the Bolt schedule that produced the run. `null` for runs ingested before the slug was
  recorded.
- **`adapterResponse`** on a historical run is the warehouse's response as dbt recorded it in
  `run_results.json`. On Snowflake it has `query_id` and `rows_affected`; on BigQuery `job_id`,
  `bytes_processed`, `bytes_billed` and `slot_ms`. Use the query or job ID to look the run up in
  warehouse query history (the `warehouse-metadata` skill has the query-performance tools).
- **`resourceCounts`** is a JSON string, not an object. Parse it before reading counts.
- **`executionTime`** is the figure the docs use for "how long did this model take to run".
  The docs do not define `runElapsedTime` separately, so do not present it as the model's build time.
- **`catalog`** (`rowCount`, `sizeBytes`, `lastModified`, `columns { name description type }`)
  comes from the warehouse catalog collected by `dbt docs generate`, so it can be older than the
  last run or missing.
- **`freshness.maxLoadedAt`** is when the source last received data; `maxLoadedAtTimeAgoInS` is
  that age in seconds at `snapshottedAt`; `criteria` and `freshnessConfig` hold the declared limits.
- **Exposure health** (`freshnessStatus`, `runStatus`, `quality`, `isHealthy`, `healthIssues`)
  is Paradime's rollup across all of the exposure's ancestors: worst source freshness, worst
  run status and worst test result.
- **`parents`, `children`, `ancestors`** each return one concrete node type, so no inline
  fragments are needed. `children` is one generation only.

## Recipes

### Test coverage

Run `TestCoverage` (page through all tests) and `AppliedModels` (page through all models).

1. For each test, take `parents` where `resourceType` is `model`. Those models are covered.
2. Coverage = models with at least one test / all models. Report it as a count and a
   percentage, and list untested models, marts first.
3. Break status down by `executionInfo.lastRunStatus`, and list failing tests with `lastFailures`
   (the number of failing rows).
4. `columnName` and `testType` say what each test checks; group by them when the user asks
   which columns are tested.

### Does this model need to run again

1. `ModelDrift` with the model's `uniqueId`. Compare `applied ... rawCode` (what last ran) with
   `definition ... rawCode` (what is in the repository). Different means it needs a run.
2. Same code: take the source ancestors' `uniqueId` values, run `SourceLoadTimes` with them as
   `uniqueIds`, and compare each `freshness.maxLoadedAt` with the model's `executeCompletedAt`.
   A source loaded after the model completed means new data is waiting.
3. A view with unchanged code does not need a run.

### How fresh is the data behind a model

1. `ModelAncestors` returns every upstream node with its `resourceType`.
2. Split the `uniqueId` values by type and pass them to `AncestorFreshness` as `modelIds`,
   `sourceIds`, `seedIds` and `snapshotIds`. The query reads up to 100 of each.
3. The oldest `maxLoadedAt` among sources bounds how fresh the model's data can be.

### Slowest models and regressions

1. `AppliedModels`, sort by `executionInfo.executionTime` descending in your own code.
2. For the top few, `ModelHistoricalRuns` with `lastRunCount` 20 and compare recent
   `executionTime` values with older ones.
3. For a deeper look at one slow run, take `adapterResponse` and hand the query or job ID to
   the query-performance tools described in the `warehouse-metadata` skill.

### Who owns this

`ModelOwnership` returns the model's `groupName` and `access`, and every group with
`ownerName` and `ownerEmail`. Match the model's `groupName` to a group's `name`. A model with no
group has no declared owner: say so, and check `meta` (`DatasetMeaning`) for an owner key the
team may use instead. For an exposure, `ownerName` and `ownerEmail` are on the exposure itself.

### What does this table mean

Start from what the user gave you:

- A model name: build the unique id and use `get_node_details` (MCP), or run a copy of
  `DatasetMeaning` with the filter changed.
- A warehouse table (`database.schema.table`): run a copy of `DatasetMeaning` with those three
  values in the filter.
- A business term: `search_catalog` first, then the above with the `unique_id` it returns.

Answer with the description, each column with its type and description, tags, and `meta`. Say
plainly when a description is empty instead of inventing one.
