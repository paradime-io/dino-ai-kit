# Dataset snapshots: how data gets from the warehouse to the artifact

Read this before writing the SQL for a chart, when a fetch fails or comes back truncated, and when the user asks how the data stays current.

## Contents

- What a snapshot is and why everything is built on one
- The 1,000-row cap and aggregating in the warehouse (worked example)
- The `truncated` rule
- Fetching: the two routes
- Profiling
- Refreshing
- Privacy

## What a snapshot is

The kit holds no warehouse credentials, and Paradime's public API has no endpoint that takes SQL and returns rows. A query runs in one of two ways: the Paradime MCP tool `run_sql_query`, which returns CSV, or a DinoAI agent session started through the Paradime API. Both return at most 1,000 rows.

So every chart, dashboard and app is built on files, written by the kit script `dataset.py`:

| File | Holds |
| - | - |
| `queries/<name>.sql` | The SQL that produced the dataset. |
| `data/<name>.csv` | The result. |
| `data/manifest.json` | Per dataset: `sql_file`, `csv_file`, `rows`, `columns` (name and type), `fetched_at`, `row_limit`, `truncated`, `backend`. |

Column types in the manifest are one of `integer`, `number`, `boolean`, `date`, `datetime`, `string`, inferred from the values. A dataset with no rows has every column typed `string`. Dataset names are lower-case letters, digits, `_` and `-`, starting with a letter or digit, at most 64 characters.

What this means for the thing you deliver, and what to tell the user:

- It shows data as of `fetched_at`. It is not live. Put that time on the page.
- It contains no Paradime API key and no warehouse credential, and it never queries the warehouse, from the browser or from a server.
- "Refresh" means: the saved queries are run again through Paradime, the files are replaced, and the artifact is rebuilt, reloaded or redeployed.

## The 1,000-row cap: aggregate in the warehouse

A chart needs tens or hundreds of points, not raw rows. Write the SQL so the warehouse does the grouping and returns exactly the grain the chart draws. Pulling raw rows and grouping them afterwards does not work here: the result is cut at 1,000 rows and the chart is wrong without saying so.

Worked example. The question: "How has revenue developed by region over the last two years?"

Wrong, raw rows:

```sql
select ordered_at, region, net_revenue
from analytics.fct_orders
where ordered_at >= '2025-01-01'
```

This returns one row per order. With 400,000 orders the result stops at 1,000, in no particular order, and a sum over them is meaningless.

Right, the grain of the chart (one point per month and region):

```sql
select
    date_trunc('month', ordered_at) as month,
    region,
    sum(net_revenue) as revenue,
    count(*) as orders
from analytics.fct_orders
where ordered_at >= '2025-01-01'
group by 1, 2
order by 1, 2
```

24 months times 5 regions is 120 rows. Date functions differ by warehouse; the `sql-query` skill covers dialects and how every statement is guarded.

Rules that follow from the cap:

- **Budget the rows before you fetch.** Rows = the product of the distinct values of every grouped column. 24 months x 5 regions x 8 categories = 960 fits. Add one more dimension and it does not. Check the counts with a one-row query (`select count(distinct region), count(distinct category) ...`) when you are not sure.
- **One dataset per chart grain.** Do not build one wide dataset for the whole dashboard. A monthly trend, a top-10 ranking and a headline number are three small queries.
- **Rankings: rank in SQL.** `order by revenue desc limit 15`. If the rest matters, add it as one `Other` row with a `union all`, so the parts still sum to the total.
- **High-cardinality series: top few plus `Other`.** Decide the top 4 in a CTE, map everything else to `'Other'`, then group.
- **Distributions: bin in SQL.** `floor(order_value / 20) * 20 as bin_floor, count(*)`. Never fetch raw values to build a histogram.
- **Scatter plots: one row per entity**, and at most 1,000 entities. Above that, aggregate to a coarser entity or take the top N by a stated measure and say so in the subtitle.
- **Totals and single numbers: their own one-row query.** Do not add up a chart dataset to get a headline unless the measure is additive and the dataset is complete.
- **Ratios, averages and distinct counts do not add up.** An app that filters and re-sums rows can only re-sum additive measures (revenue, orders). For a ratio, fetch the numerator and denominator as two columns and divide after summing. For a distinct count (customers), fetch it at every grain you intend to show; summing monthly distinct customers over a year counts people twice.
- **Return every period.** The chart axis shows the periods present in the data, in order. A month with no rows is simply missing from the axis, so join to a date spine or the calendar model when gaps are possible.
- **Name columns for people.** `revenue`, `month`, `region`: the names appear in tables and tooltips.

## The `truncated` rule

After every fetch, read the dataset's entry in `data/manifest.json` (or the output of `dataset.py list`):

- `truncated` is `true`, or `rows` equals `row_limit`: the dataset is **incomplete**. Do not chart it as if it were whole. Aggregate to a coarser grain, narrow the time range, or keep top N plus `Other`, then fetch again.
- `rows` is below `row_limit` and `truncated` is `false`: the dataset is complete.

Pass `--limit 1000` when fetching chart datasets. The guard's default limit is 100 rows, which would cut a 120-row result.

If a result that legitimately has exactly 1,000 rows must be used, prove it is complete with a count query on the same grouping, and tell the user. If the user insists on shipping a truncated dataset, the templates show an "incomplete data" warning on the page; leave it there.

## Fetching: the two routes

`KIT` is the kit root (see "Connect to Paradime" in SKILL.md). `PROJECT` is the folder that holds `queries/` and `data/`. Check that `"$KIT/scripts/dataset.py"` exists before the first call; if it does not, the kit install is incomplete, so stop and say so.

Running a query uses the user's warehouse compute, and the API route also starts a DinoAI agent session. Show the user the queries you are about to run and get a yes before the first fetch. One approval can cover the batch.

**Route 1, Paradime MCP tools.** For each dataset:

1. Guard the statement with the limit a chart dataset needs:
   `python3 "$KIT/scripts/sql_guard.py" check --file "$PROJECT/queries/<name>.sql" --limit 1000 [--dialect <warehouse>]`
   It must print `"allowed": true`. Use the statement in its `sql` field from here on, since that is what will run.
2. Call the MCP tool `run_sql_query` with that statement. Follow the tool's own input schema for argument names. It returns CSV. The Paradime docs list it for Snowflake, BigQuery, Databricks and Redshift.
3. Write the CSV text to a temporary file exactly as returned, then record it:
   `python3 "$KIT/scripts/dataset.py" --dir "$PROJECT" save --name <name> --sql-file <guarded.sql> --limit 1000 --csv-file <result.csv>`
   (`--csv-file -` reads the CSV from standard input. `--limit` is the row limit that was in force; it is what `truncated` is judged against.)

This is the route to prefer when both are available: the CSV comes straight from the tool.

**Route 2, Paradime API.** One command guards the SQL, has a DinoAI agent run it, and writes the files:

```bash
python3 "$KIT/scripts/dataset.py" --dir "$PROJECT" fetch --name <name> --sql-file "$PROJECT/queries/<name>.sql" --limit 1000 [--dialect <warehouse>] [--agent <agent name>] [--timeout <seconds>]
```

The rows come back inside the agent's reply, so spot-check a figure or two against a one-row total query when exact numbers matter. This route needs an API key with the DinoAI agent API capability, and the SQL Execution Tool switched on for the workspace (a workspace admin does that under Settings, DinoAI, SQL Execution Tool). An agent query on Snowflake that runs longer than 60 seconds keeps running and is stopped by Snowflake after 15 minutes; on other warehouses it must finish within the agent's 5-minute tool limit. A slow query is a reason to aggregate from a mart model instead of raw tables.

Common failures:

| What you see | What to do |
| - | - |
| The guard prints `"allowed": false` | The statement is not a single read-only query. Fix the SQL; do not pass `--allow-write` for a chart. |
| A table or column does not exist | Go back to `discovery-metadata` or `warehouse-metadata` and confirm the names. |
| The agent cannot run SQL | Ask a workspace admin to enable the SQL Execution Tool, or use the MCP route. |
| The fetch times out (exit code 6) | Query a smaller, pre-aggregated model, narrow the date range, or raise `--timeout`. |
| Exit code 7: the agent's reply held no usable CSV | Run it once more. If it repeats, use the MCP route. |
| "The CSV header repeats a column name" | Give every selected column its own alias in the SQL. |
| `rows` is 0 | Check the filters and the date range before building anything; show the user the empty result. |

## Profiling

```bash
python3 "$KIT/scripts/dataset.py" --dir "$PROJECT" profile --name <name>
python3 "$KIT/scripts/dataset.py" --dir "$PROJECT" list
```

`profile` prints JSON with, for each column, its type, null count, distinct count, minimum, maximum and sample values. Read it before choosing a chart: the types and distinct counts decide the form (see `chart-design.md`), the minimum and maximum of the date column give the time range for subtitles, and null counts tell you what to mention or filter.

## Refreshing

The procedure is always the same three steps:

1. Run every saved query again through Paradime, so `data/*.csv` and `data/manifest.json` are replaced. Through the API route:
   ```bash
   for f in "$PROJECT"/queries/*.sql; do
     python3 "$KIT/scripts/dataset.py" --dir "$PROJECT" fetch --name "$(basename "$f" .sql)" --sql-file "$f" --limit 1000
   done
   ```
   Through MCP, repeat guard, `run_sql_query`, `save` for each file.
2. Check `truncated` again. Data grows; a query that fitted last month may not fit now.
3. Rebuild, reload or redeploy the artifact so it reads the new files.

Who runs it:

- **On request.** The user asks the agent to refresh. This is the default; say so at handover.
- **On a schedule inside Paradime.** A Bolt schedule can run a DinoAI programmable agent with the "Run DinoAI Background Agent" command (in schedules-as-code: `paradime dinoai --agent=<name> --message="<task>"`). Bolt runs the agent inside the workspace, so the schedule needs no API key; each run is a fresh agent session and Bolt waits up to 1 hour for it. The agent would re-run the saved queries and put the refreshed files where the app is deployed from, for example by opening a pull request. That requires the project to live in the repository connected to Paradime, and it puts data in that repository, so agree both with the user first. The `dinoai-agents` skill covers defining the agent and `bolt-create-pipeline` covers the schedule.
- **On a schedule outside Paradime.** The user's own scheduler or CI runs the loop above with a Paradime API key held in that system's secret store, then redeploys. The key stays in the scheduler; it never goes into the app.

Creating a schedule or an agent is a change in the user's Paradime workspace. Show exactly what will be created and wait for a yes.

## Privacy

Query results can hold personal or commercial data.

- Keep `data/` out of git by default. The generated project's `.gitignore` does this; leave it unless the user decides the data may be committed.
- Prefer aggregates to row-level records. Do not select names, emails or identifiers the chart does not need.
- An artifact that embeds or ships the data (a single HTML file, a deployed app with its `data/` folder) is a copy of that data. Ask before publishing, deploying, uploading or sending it anywhere, and say what data it contains.
