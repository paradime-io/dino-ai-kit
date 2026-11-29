# Query performance: Snowflake and BigQuery

Paradime documents query-analysis tools for two warehouses. For the others, use the
warehouse's own query history through the `sql-query` skill and its documentation.

| Warehouse | DinoAI tool id | Input | Reads |
| - | - | - | - |
| Snowflake | `get_snowflake_query_performance_stats` | a Snowflake query ID (a UUID such as `01b3f2c4-0000-1234-abcd-ef0123456789`) | `SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY` and `GET_QUERY_OPERATOR_STATS()` |
| BigQuery | `get_bigquery_query_performance_stats` | a BigQuery job ID (such as `bquxjob_28b5b82e_19c066dea29`), optional `start_date` and `end_date` | `INFORMATION_SCHEMA.JOBS_BY_ORGANIZATION` |

What comes back:

- **Snowflake**: execution time and phase timings (compilation, queue, execution), warehouse
  usage, bytes scanned, cache efficiency, row counts and partition details, spill to local and
  remote storage, and operator-level statistics from the execution plan.
- **BigQuery**: query duration and phase timings, slot consumption, bytes processed and bytes
  billed, cache hit, partition usage, shuffle spill, and queue time against execution time. The
  search window defaults to the last 7 days; give explicit dates for an older job or a large
  organisation, because a wider window is slower.

These tools exist for DinoAI agents and the Code IDE copilot. They are not among the Paradime
MCP server's tools, so from this kit they run through a DinoAI agent.

## Step 1: Get the query or job ID

- **The user has it** (from Snowflake Query History, the BigQuery console's job history, or logs): use it.
- **It is a dbt model's run**: every historical run records the warehouse's response.
  - MCP: `get_model_performance` returns each run's `adapterResponse` (Snowflake `query_id`,
    BigQuery `job_id`), newest first.
  - Discovery API: the `ModelHistoricalRuns` query in the `discovery-metadata` skill selects
    `adapterResponse`, with `executionTime` and `status` for each run. On Snowflake it also has
    `rows_affected`; on BigQuery `bytes_processed`, `bytes_billed` and `slot_ms`, which often
    answers a cost question without going further.
- **Neither**: find it in query history with SQL (below), filtered by time and text.

## Step 2: Ask the agent

An agent session consumes DinoAI credits: tell the user and get a yes first.

```bash
python3 "$KIT/scripts/dino_agent.py" run --message "Use get_snowflake_query_performance_stats for query 01b3f2c4-0000-1234-abcd-ef0123456789. Report: total elapsed time split into compilation, queue and execution; bytes scanned and partitions scanned against total; cache use; spill to local and remote storage; the three most expensive operators. Then name the single biggest bottleneck. Do not run other queries and do not change any file."
```

```bash
python3 "$KIT/scripts/dino_agent.py" run --message "Use get_bigquery_query_performance_stats for job bquxjob_28b5b82e_19c066dea29 with start_date 2026-11-20 and end_date 2026-11-22. Report: duration, queue time against execution time, slot milliseconds, bytes processed and bytes billed, cache hit, partitions used. Then name the single biggest bottleneck. Do not run other queries and do not change any file."
```

Say what to focus on (slow execution, spill, queueing, bytes billed, cache). A focused request
gets a diagnosis; an open one gets a generic summary.

## Step 3: Read the result

| Signal | Likely meaning | Usual fix |
| - | - | - |
| Queue time large against execution time | The warehouse or reservation was busy, not the query | Schedule away from the peak, or resize. A sizing change is the user's decision |
| Spill to local, then remote storage (Snowflake) | The operation did not fit in memory | Reduce rows before joins and aggregations; a larger warehouse as a last resort |
| Partitions scanned close to total | No pruning | Filter on the clustering or partition column |
| Bytes processed high, few rows returned (BigQuery) | Whole columns or the whole table scanned | Select fewer columns, filter on the partition column |
| One join or aggregate operator dominates | Row explosion or a skewed key | Check the join keys for duplicates |
| No cache use on a repeated query | Non-deterministic functions or changing filters | Make the repeated part deterministic |

Present the numbers, the bottleneck, and one or two concrete changes to the model's SQL. A
change to warehouse size, reservations or schedules is proposed, never applied, from this skill.

## Errors

- `[ERROR]` on Snowflake: the connection's role needs access to `SNOWFLAKE.ACCOUNT_USAGE`.
- The Snowflake tool needs a valid query UUID. A dbt invocation ID or a Bolt run ID is not one.
- BigQuery job not found: it ran outside the 7-day default window (give dates), in another
  project, or the credential cannot read organisation-level jobs.
- `ACCOUNT_USAGE.QUERY_HISTORY` lags behind real time, so a query from the last few minutes may
  not be there yet.

## SQL fallback: finding queries in history

Run these through the `sql-query` skill's guard. They read query text, which can contain
literal values from the data, so show only what is needed.

Snowflake, slowest queries of the last day (`total_elapsed_time` is in milliseconds):

```sql
select q.query_id, q.warehouse_name, q.start_time, q.total_elapsed_time, q.bytes_scanned,
       q.partitions_scanned, q.partitions_total,
       q.bytes_spilled_to_local_storage, q.bytes_spilled_to_remote_storage,
       left(q.query_text, 200) as query_start
from snowflake.account_usage.query_history q
where q.start_time >= dateadd(day, -1, current_timestamp())
  and q.execution_status = 'SUCCESS'
order by q.total_elapsed_time desc
limit 20
```

Snowflake, operator statistics of one query:

```sql
select *
from table(get_query_operator_stats('01b3f2c4-0000-1234-abcd-ef0123456789'))
```

BigQuery, most expensive jobs of the last day in one project and region:

```sql
select j.job_id, j.user_email, j.creation_time, j.total_bytes_processed, j.total_bytes_billed,
       j.total_slot_ms, j.cache_hit, substr(j.query, 1, 200) as query_start
from `my-project`.`region-us`.INFORMATION_SCHEMA.JOBS_BY_PROJECT j
where j.creation_time >= timestamp_sub(current_timestamp(), interval 1 day)
  and j.job_type = 'QUERY'
  and j.state = 'DONE'
order by j.total_bytes_billed desc
limit 20
```

Always keep the `creation_time` filter: `JOBS` views are partitioned by it and the filter is
what keeps the query itself cheap.
