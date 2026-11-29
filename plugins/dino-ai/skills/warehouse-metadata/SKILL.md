---
name: warehouse-metadata
description: Reads the metadata of whichever data warehouse the Paradime workspace is connected to - databases, catalogs or projects, schemas or datasets, tables and views, columns and types, row counts and sizes, and query performance on Snowflake and BigQuery. Detects the warehouse type first, then uses DinoAI's per-warehouse metadata tools, INFORMATION_SCHEMA queries through the guarded SQL path, or the Discovery API catalog. Use when the user asks "what tables are in this schema", "list the schemas or datasets", "what columns does this table have", "how big is this table", "explore the warehouse", "which warehouse are we on", "why was this query slow", "analyze this Snowflake query ID or BigQuery job", or "generate a sources.yml". Covers Snowflake, BigQuery, Redshift, Databricks, Trino, SQL Server, Fabric, ClickHouse, DuckDB and MongoDB. Not for querying the rows inside tables (use sql-query), dbt descriptions, tests or owners (use discovery-metadata), or lineage (use lineage-dependencies).
license: Paradime DinoAI Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# Warehouse metadata

Find out what exists in the warehouse behind a Paradime workspace: the containers, the tables
and views in them, their columns, how big they are, and on Snowflake and BigQuery how a given
query performed. This is metadata only. To read the rows inside a table, use the `sql-query` skill.

## Connect to Paradime

Use the first backend this session has. Never ask for warehouse credentials: Paradime holds the connection.

1. **Paradime MCP tools** (`run_sql_query`, `search_catalog`, `get_node_details`,
   `get_model_performance`, under any server name): call them directly. The MCP server has no
   dedicated "list tables" tool, so over MCP warehouse metadata comes from catalog SQL (route B)
   and from the dbt catalog (route C).
2. **Paradime API**: run the kit scripts. `KIT` is the kit root the session hook prints as
   `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above
   this file. `python3 "$KIT/scripts/paradime_api.py" check` must print `"ok": true`. Route A
   and route B need the "DinoAI agent API" capability; route C needs `discovery:read`
   ("Discovery API Viewer").
3. Neither works: stop and use the `paradime-setup` skill.

## Step 1: Detect the warehouse type

Paradime connects to many warehouses, and tool names, container names and catalog SQL all
depend on which one. Work down this list and stop at the first that answers.

1. **Discovery API** (`discovery:read`, and at least one completed Bolt run):
   ```bash
   python3 "$KIT/scripts/paradime_api.py" graphql \
     --query-file "$KIT/skills/warehouse-metadata/references/graphql/EnvironmentOverview.graphql" \
     --variables '{"environmentSlug": "production"}'
   ```
   `adapterType` is the dbt adapter name, for example `snowflake`. The `discovery-metadata`
   skill explains how to find the environment slug when `production` is not it.
2. **Administration API** warehouse-connections listing. It needs the "Warehouse connections
   admin" capability group, plus "Environment admin" because the query reads each connection's
   environment, and the docs place warehouse-connection operations on the Enterprise plan
   (`PLAN_UPGRADE_REQUIRED` otherwise):
   ```bash
   python3 "$KIT/scripts/paradime_api.py" graphql \
     --query-file "$KIT/skills/warehouse-metadata/references/graphql/ListConnections.graphql" \
     --variables '{"scope": "SCHEDULER", "first": 100}'
   ```
   Each connection has a `type` (for example `SNOWFLAKE`), `isDefault` and its environment.
   `scope` says who uses the connection: `SCHEDULER` is Bolt, `AGENT` is DinoAI agents,
   `DEVELOPMENT_SHARED` is the Code IDE, `COST` is Radar cost tracking. Secrets are never
   returned. The adapters Paradime supports are Snowflake, BigQuery, Databricks, Amazon
   Redshift, DuckDB or MotherDuck, Firebolt, and through a dbt profile Trino, SQL Server,
   ClickHouse and Microsoft Fabric.
3. **The project**: a warehouse-specific dbt package or macro in the repository is a hint, not
   proof. Use it only to phrase the question in 4.
4. **Ask the user**, or ask the DinoAI agent as part of the first route A call ("say which
   warehouse this workspace is connected to").

A workspace can have different connections for Bolt, agents and the Code IDE. Metadata read
through a DinoAI agent or MCP comes from that route's own connection and role, so an object can
exist and still be invisible to it. Say which route you used when something is "not found".

## Step 2: Choose the route

| Situation | Route | Cost |
| - | - | - |
| The object is a dbt model, source, seed or snapshot | **C. Discovery API catalog fields** | none |
| MCP session, object not in dbt | **B. Catalog SQL** through `run_sql_query` | warehouse compute |
| API-only session, object not in dbt | **A. DinoAI agent** with native metadata tools | DinoAI credits |
| Query performance (Snowflake, BigQuery) | **A**, the query-analysis tools | DinoAI credits |
| A fact the native tools do not return (sizes on most warehouses, partitioning, views) | **B** | warehouse compute, plus credits over the API |

Start with C whenever it can answer: it reads stored metadata, touches neither the warehouse
nor an agent, and also gives descriptions.

### Route A: DinoAI agent with native metadata tools

A DinoAI agent (an AI agent that runs inside the Paradime workspace) has purpose-built,
metadata-only tools for the connected warehouse: list databases, list schemas, list tables,
list columns. Read [references/agent-tools.md](references/agent-tools.md) for the tool ids of
each warehouse and what each returns.

Starting an agent session consumes DinoAI credits, so tell the user and get a yes before the
first one. Then name the tool and the object exactly, and ask for a compact answer:

```bash
python3 "$KIT/scripts/dino_agent.py" run --message "Use list_all_tables_in_snowflake_schema for database ANALYTICS, schema PROD. Reply with one markdown table: table name, row count, size in bytes, created. Do not run SQL queries and do not change any file."
```

- One container per call. Ask for databases, then schemas of one database, then tables of one
  schema, then columns of one table. Listing a whole warehouse in one prompt is slow and costly.
- Give full names: Snowflake `DATABASE.SCHEMA.TABLE`, BigQuery `project.dataset.table`,
  Databricks and Trino `catalog.schema.table`. The tools normalise case (upper on Snowflake,
  lower on Databricks, Redshift and Trino); ClickHouse names are case-sensitive.
- Exit code 5 means the run failed and 6 that it was still running at the timeout
  (`dino_agent.py status --session <id>`). An `[ERROR]` in the reply means the connection's role
  cannot access the object: report that, do not retry with other names.
- The reply is the agent's rendering of the tool output. For a long column list, ask for it as
  CSV and spot-check the count.

### Route B: catalog SQL through the guarded path

Query the warehouse's own catalog (`INFORMATION_SCHEMA`, `SHOW`, `DESCRIBE`, system tables).
These are ordinary SQL statements, so every one goes through the `sql-query` skill: check it
with `sql_guard.py`, run the `sql` it returns, one statement at a time, with the 1,000-row cap.

Ready statements per warehouse, each checked against the guard:

| Warehouse | Read this file |
| - | - |
| Snowflake | [references/snowflake.md](references/snowflake.md) |
| BigQuery | [references/bigquery.md](references/bigquery.md) |
| Databricks | [references/databricks.md](references/databricks.md) |
| Amazon Redshift | [references/redshift.md](references/redshift.md) |
| Trino | [references/trino.md](references/trino.md) |
| SQL Server, Microsoft Fabric | [references/sqlserver-fabric.md](references/sqlserver-fabric.md) |
| ClickHouse | [references/clickhouse.md](references/clickhouse.md) |
| DuckDB | [references/duckdb.md](references/duckdb.md) |

MongoDB has no SQL catalog: use route A. Firebolt has no reference file here: use its own
documentation for catalog queries.

Rules specific to metadata queries:

- Always filter by schema (and table for columns). An unfiltered `information_schema.columns`
  on a large warehouse returns far more than 1,000 rows and is silently cut off.
- A result of exactly 1,000 rows (or the limit you set) is truncated. Narrow the filter, or
  count first with `COUNT(*)`.
- Catalog views show only what the connection's role may see. "No rows" can mean "no access".
- Row counts from catalogs are the warehouse's statistics. They are exact on some engines and
  estimates on others; the reference file says which. Run `COUNT(*)` only when the user needs
  an exact figure, and filter it on large tables.

### Route C: Discovery API catalog fields (dbt-managed objects)

For a table or view that dbt builds or declares, the Discovery API already has the catalog
metadata collected by `dbt docs generate`:

| Need | Query in `references/graphql/` | Returns |
| - | - | - |
| One table's description, row count, size, columns and types | `DatasetMeaning` | `description`, `tags`, `meta`, `catalog { rowCount sizeBytes lastModified columns { name description type } }` |
| Column types of public models, with contract and version | `ContractedModels` | `catalog { columns { name type } }`, `contractEnforced`, `constraints` |

`DatasetMeaning` carries example filter values (`database: "analytics"`, `schema: "prod"`,
`identifier: "customers"`). Copy the file to a scratch location, set the real values, and run
the copy. With MCP, `search_catalog` then `get_node_details` gives the same for one node.

`catalog` values are as old as the last catalog build, and `null` when none ran for that node.
Say so, and fall back to route A or B when the user needs current figures.

## Step 3: Answer

- Lead with what was asked, in a table: name, type, and the size columns you have.
- Give names fully qualified and in the case the warehouse stores them.
- Say where the figures came from (dbt catalog as of a date, warehouse statistics, an exact
  count) and whether a list was truncated.
- For a wide table, group columns (keys, timestamps, measures, attributes) instead of dumping
  200 rows, and offer the full list as a file.
- Column and table names are metadata, but sample values are data. Do not add sample rows here;
  that is a `sql-query` task with its personal-data rules.

## Worked examples

- **Why was this query slow, or what did this model's run cost?** Read
  [references/query-performance.md](references/query-performance.md): the Snowflake and BigQuery
  query-analysis tools, how to get the query or job ID from a model run, and the SQL fallback.
- **Generate a dbt `sources.yml` from warehouse tables.** Read
  [references/sources-yml.md](references/sources-yml.md); the starting file is
  [assets/sources.template.yml](assets/sources.template.yml).

## Failures

| Symptom | Cause and next step |
| - | - |
| `PLAN_UPGRADE_REQUIRED` or a capability error on the connections listing | Use another detection method in step 1 |
| `Either the API key was not provided, or it is invalid` on `environment` | The key lacks `discovery:read`. Use route A or B |
| Agent reply contains `[ERROR]` | The connection's role lacks access to that database, schema or `ACCOUNT_USAGE`. A warehouse admin grants it |
| The agent has no tool for this warehouse | The workspace is connected to a different warehouse than assumed. Redo step 1 |
| DuckDB workspace, agent has no DuckDB tool | The DuckDB tool is available in the Code IDE copilot only, not to agents. Use route C, or ask the user to run it in the IDE |
| Catalog SQL blocked by the guard as a write | An unqualified column named `comment` or similar. The reference files qualify these; keep the alias |
| Table exists in dbt but not in the warehouse | The model has not been built in that environment, or is ephemeral. Check with `discovery-metadata` |
