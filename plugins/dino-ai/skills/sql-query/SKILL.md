---
name: sql-query
description: Runs one SQL query against the data warehouse connected to Paradime, with guard rails - every statement is checked by the kit's SQL guard first, read-only by default, one statement per call, a row limit of 100 that never goes above Paradime's 1,000-row cap, and write statements only after the user approves the exact text. Use when the user asks to "query the warehouse", "run this SQL", "how many rows or orders or users", "show me the top N", "check the data in this table", "profile this column", "what are the distinct values", or needs numbers from Snowflake, BigQuery, Databricks, Redshift, Trino, ClickHouse, SQL Server, Microsoft Fabric or DuckDB through Paradime. Not for dbt descriptions, tests, owners or run status (use discovery-metadata), not for listing schemas, tables and columns (use warehouse-metadata), not for lineage (use lineage-dependencies), and not for charts or apps built from a result (use data-visualization, streamlit-app or react-data-app).
license: Paradime Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# SQL query

Run a SQL statement on the warehouse through Paradime and return a small, correct result. The
warehouse holds production data and bills for compute, so this skill is strict on purpose.
Follow the rules below even when the user is in a hurry.

## Rules that always hold

1. **Guard first.** Pass every statement through `sql_guard.py check` and run the `sql` value
   it returns, never the text you started with. The guard is what applies the row limit.
2. **Read-only by default.** `SELECT`, `WITH`, `SHOW`, `DESCRIBE`, `EXPLAIN` and similar. A
   blocked statement is not retried in a different shape to get past the guard.
3. **One statement per call.** Each statement is checked and reviewed on its own.
4. **Writes need the user's explicit yes** to the exact statement, shown verbatim. See
   "Write statements".
5. **Row limit 100 by default, never above 1,000.** Paradime returns at most 1,000 rows
   whatever the SQL asks for.
6. **Aggregate in the warehouse.** Ask for counts, sums and groups, not raw rows to add up later.
7. **Look names up, do not guess them.** A guessed table name costs a failed query and a
   guessed column can silently answer the wrong question.
8. **Say when a result was cut off.**
9. **Results can hold personal data.** Keep them out of committed files and show no more rows
   than the answer needs.

## Connect to Paradime

Use the first backend this session has. Never ask for warehouse credentials: Paradime holds the connection.

1. **Paradime MCP tool** `run_sql_query` (under any server name): executes SQL on the warehouse
   and returns the result as CSV. The docs list Snowflake, BigQuery, Databricks and Redshift for it.
2. **Paradime API**: run the kit scripts. `KIT` is the kit root the session hook prints as
   `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above
   this file. `python3 "$KIT/scripts/paradime_api.py" check` must print `"ok": true` and the key
   needs the "DinoAI agent API" capability. The public GraphQL API and the Python SDK have no
   endpoint that runs SQL, so over the API a DinoAI agent (an AI agent that runs inside the
   Paradime workspace) runs the statement with its SQL Execution Tool and relays the result.
3. Neither works: stop and use the `paradime-connect` skill.

The guard (`sql_guard.py`) runs locally and is used with both backends. Read
[references/agent-route.md](references/agent-route.md) before the first query over the API
route: it covers what a workspace admin must enable, credits, timeouts, and how to check that
the agent relayed the rows unchanged.

## Workflow

### 1. Know the warehouse type

The SQL dialect depends on the warehouse. Take it from `adapterType` (the `warehouse-metadata`
skill shows how), from the project's dbt profile, or ask the user. Read
[references/dialects.md](references/dialects.md) when writing for a warehouse whose syntax you
have not confirmed in this session: quoting, `LIMIT` versus `TOP`, date functions and sampling differ.

### 2. Find the tables and columns

Before writing the statement, get the fully qualified table name and the real column names and types:

- A dbt model or source: MCP `search_catalog` then `get_node_details`, or the
  `discovery-metadata` skill (`DatasetMeaning` gives columns and types). `get_lineage` and
  `get_column_level_lineage` name each node's production table as `relation`
  (`database.schema.table`), ready to query.
- A table dbt does not manage: the `warehouse-metadata` skill.

Read the column descriptions too. They say which timestamp is the event time, which status
values exist, and whether amounts are in cents.

### 3. Write the statement

- Qualify every object: `database.schema.table` (BigQuery `project.dataset.table`, ClickHouse
  `database.table`). The session's default database and schema belong to the Paradime
  connection, not to you.
- Name the columns. The guard warns on `SELECT *`, which reads and returns every column.
- Prefer one aggregate query over many rows: `COUNT`, `SUM`, `MIN`, `MAX`, `GROUP BY`.
- Put a filter on large fact tables before the first run, normally a date range on the
  partition or event-date column. Start narrow (7 days) and widen once the query is known to be cheap.
- Add `ORDER BY` whenever a limit applies, so the rows returned are a defined set.
- No trailing semicolon is needed. Do not chain statements.
- An unqualified column named like a write keyword (`comment`, `set`, `replace`, `call`,
  `use`, `load`, `copy`, `get`) makes the guard treat the statement as a write. Qualify it with
  a table alias (`t.comment`) or quote it.

### 4. Check it with the guard

```bash
python3 "$KIT/scripts/sql_guard.py" check --file query.sql --dialect snowflake --limit-argument   # MCP route
python3 "$KIT/scripts/sql_guard.py" check --file query.sql --dialect snowflake                    # API route
# or: --sql "select ..."      optional: --limit 500
```

On the MCP route always pass `--limit-argument`: `run_sql_query` takes the row limit as its own
`limit` argument and asks for no `LIMIT` in the SQL, so the guard adds none and hands you the limit
as `limit.value`. A `LIMIT` the statement already has stays in it (lowered to 1,000 if higher):
next to its `ORDER BY` it decides which rows a top-N keeps, which the tool's outer limit cannot.

Always pass `--dialect`. For SQL Server, Microsoft Fabric and Synapse pass `tsql`, `sqlserver`,
`fabric` or `synapse`: those have no `LIMIT` clause, so the guard adds none and warns when
`SELECT TOP n` is missing. Add the `TOP` yourself on the API route; on the MCP route the tool's
`limit` argument bounds the rows, so leave `TOP` out.

The guard prints one JSON object. Exit code 0 means the statement may run, 1 means it is blocked.

| Field | Use |
| - | - |
| `allowed` | `false`: do not run it. `reasons` says why |
| `sql` | the statement to run: with `LIMIT` added or lowered; with `--limit-argument`, with no `LIMIT` added |
| `read_only`, `statement_type` | what the guard classified it as |
| `limit.value`, `limit.applied`, `limit.note` | the row limit in force. Keep `value` for step 6; on the MCP route it is the tool's `limit` argument |
| `warnings` | fix these before running (for example `SELECT *`, or a missing `TOP`) |

What the guard does to limits: no limit present, it appends `LIMIT 100` (or `--limit`); a
trailing limit above 1,000 is lowered to 1,000; `SHOW`, `DESCRIBE` and `EXPLAIN` get no limit
and are capped by Paradime at 1,000 rows. A workspace can lower the defaults with the
environment variables `DINO_SQL_DEFAULT_LIMIT` and `DINO_SQL_MAX_LIMIT`; nothing raises the cap
above 1,000.

The guard reads keywords, it does not parse SQL fully, and the warehouse role's privileges are
the real boundary. It blocks `SELECT ... INTO <table>`, which creates a table on SQL Server,
Fabric and Redshift. It cannot tell that a `SELECT` calls a function with side effects: treat
such a statement as a write yourself.

### 5. Run the guarded statement

- **MCP**: call `run_sql_query` with the guard's `sql` as `query` and its `limit.value` as
  `limit`. The tool's default limit is 10 rows, so never leave `limit` out. If the tool's schema
  in this session names its arguments differently, follow the schema. The tool runs the statement
  inside an outer `SELECT`, so `SHOW`, `DESCRIBE` and `EXPLAIN` fail through it:
  read `INFORMATION_SCHEMA` views instead. For a top-N, keep `ORDER BY ... LIMIT n` in the
  statement; for a full result, do not rely on the row order and sort before showing it.
- **API**, when the result should be kept as a dataset: `dataset.py fetch` runs the guard
  itself, has a DinoAI agent run the statement, and stores the result.
  ```bash
  python3 "$KIT/scripts/dataset.py" --dir . fetch --name orders_by_day \
    --sql-file query.sql --dialect snowflake --limit 500
  ```
- **API**, for a one-off answer: see `references/agent-route.md` for the `dino_agent.py` call.

To keep a CSV you got from MCP, store it with
`python3 "$KIT/scripts/dataset.py" --dir . save --name orders_by_day --sql-file query.sql --csv-file result.csv`
(`--csv-file -` reads standard input). Both commands write `queries/<name>.sql`,
`data/<name>.csv` and an entry in `data/manifest.json`.

### 6. Check the result before using it

- **Truncated?** If the number of rows returned equals the limit in force (or 1,000), more rows
  probably exist. Say so, and get the real total with a `COUNT(*)` query or narrow the filter.
  Never present a cut-off result as complete, and never sum or average over one. A dataset
  stored with `dataset.py` records this as `truncated` in `data/manifest.json`, next to `rows`
  and `row_limit`.
- **Plausible?** Zero rows, a single null, or a total far from what the user expects usually
  means a wrong filter, a wrong join or the wrong table. Check before reporting.
- **Error?** Read the warehouse message. "Object does not exist" means the name is wrong or the
  Paradime connection's role cannot see it: go back to step 2, do not try name variations.

### 7. Show the answer

- State the answer in a sentence, then a small table. Ten to twenty rows is usually enough.
- Show the SQL that ran (the guarded text), so the user can check it.
- Say which filter and limit applied, and whether the result was truncated.
- Do not paste the whole CSV into chat. Offer the stored dataset or a summary instead.
- **If it should happen again**, every week or whenever a number moves, offer to turn it into a DinoAI agent that runs this analysis on a schedule and posts it to Slack (the `dinoai-agents` skill, which has a weekly digest and an anomaly investigator to start from).

## Personal data

Rows can contain names, emails, phone numbers, addresses, account or device identifiers, and
free text. Before running, drop such columns if the question does not need them, or aggregate
them away. Then:

- Do not write a result that could hold personal data into a file that gets committed.
  `dataset.py` writes under `data/` in the project directory: store only aggregated or
  de-identified results there, or make sure `data/` is in `.gitignore` first.
- Do not echo rows with personal data into chat beyond what the user asked to see.
- Do not put row values into commit messages, pull request text or issue comments.

## Write statements

Anything that is not read-only (`INSERT`, `UPDATE`, `DELETE`, `MERGE`, `CREATE`, `ALTER`,
`DROP`, `TRUNCATE`, `GRANT`, `CALL`, `COPY`, `USE`, `SET` and the rest) is blocked by the guard
with exit code 1.

1. Ask whether this belongs in the dbt project instead. Tables and views that should persist
   are dbt models, changed through a pull request, not through ad hoc SQL.
2. If it must run: show the user the exact statement, in a code block, with the target object
   fully qualified, and say what it will change and that it may not be reversible. For
   `UPDATE` and `DELETE`, first run a read-only `SELECT COUNT(*)` with the same `WHERE` clause
   and show the number of rows affected.
3. Wait for an explicit yes to that exact text. A general "go ahead" from earlier in the
   conversation does not count, and a changed statement needs a new yes.
4. Check it with `--allow-write` and run the `sql` it returns, one statement at a time:
   ```bash
   python3 "$KIT/scripts/sql_guard.py" check --file statement.sql --dialect snowflake --allow-write
   ```
   No row limit is added to a write. `dataset.py fetch` does not run writes; use MCP
   `run_sql_query` or the `dino_agent.py` call in `references/agent-route.md`.
5. Report what the warehouse answered, then verify with a read-only query.

Never pass `--allow-write` to make a blocked read pass. If the guard misreads a read as a
write, fix the statement (see step 3 of the workflow).

## Limits

| Limit | Value |
| - | - |
| Rows returned by Paradime | at most 1,000, whatever the SQL asks for |
| Default row limit applied by the guard | 100 |
| MCP `run_sql_query` warehouses listed in the docs | Snowflake, BigQuery, Databricks, Redshift |
| Agent query on Snowflake | waits 60 seconds, then keeps running and is collected by query ID; Snowflake stops it after 15 minutes |
| Agent query on other warehouses | must finish within the 5-minute tool limit |
| SQL Execution Tool for agents | off until a workspace admin enables it in Settings, DinoAI |
| DinoAI agent sessions | consume DinoAI credits |

## Failures

| Symptom | Cause and next step |
| - | - |
| Guard exit 1, "Found N statements" | Split it and run one statement at a time |
| Guard exit 1, "Not a read-only statement" on a query you meant as a read | A column or alias named like a write keyword. Qualify or quote it |
| `run_sql_query` returns nothing or an integration error | No warehouse is connected to the workspace, or the user's role cannot use it. Use `paradime-connect` |
| The agent says it has no SQL tool | The SQL Execution Tool is off. A workspace admin enables it in Settings, DinoAI |
| Query timed out | Narrow the date range, aggregate more, select fewer columns. Do not just rerun it |
| Syntax error near `LIMIT` | A T-SQL warehouse checked without `--dialect`. Recheck with the dialect and use `TOP` |
| Exactly 100 or 1,000 rows | Truncated. See step 6 |
| `dataset.py` exit 7 | The agent's reply held no usable CSV. Rerun once; if it repeats, use MCP `run_sql_query` and `dataset.py save` |
