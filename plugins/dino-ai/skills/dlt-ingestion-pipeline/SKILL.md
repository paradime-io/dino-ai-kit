---
name: dlt-ingestion-pipeline
description: Builds a dlt (data load tool, by dltHub) ingestion pipeline that loads data from an API, a SQL database, files or a SaaS tool into the warehouse, inside the dbt project Paradime runs, and schedules it in Bolt ahead of the dbt build. Writes the pipeline in Python with Poetry, keeps every credential in Paradime environment variables (never in code or in this conversation), separates development and production schemas, makes loads incremental with merge, adds the dbt sources and staging models for the loaded tables, and hands the schedule to Bolt. Use when the user says "ingest data from Stripe or HubSpot or Postgres", "load this API into Snowflake or BigQuery", "build a dlt pipeline", "dltHub", "replace our Fivetran connector", "pull a Google Sheet into the warehouse every morning", "schedule an extract and load before dbt". Not for transforming data already in the warehouse (dbt models), or scheduling dbt alone (bolt-create-pipeline).
license: Paradime Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# dlt ingestion pipeline

dlt is an open-source Python library that extracts data from a source, infers a schema, and loads it into a destination. In Paradime it lives in the same repository as the dbt project: you develop it in the Code IDE (or a local checkout), and a Bolt schedule runs it with `poetry run python ...` before `dbt build`, so the loaded tables are fresh when the models run.

What this skill produces, in the user's dbt repository:

```
pyproject.toml, poetry.lock     at the dbt project root, next to dbt_project.yml
python_dlt/<name>_pipeline.py   the pipeline
python_dlt/.dlt/config.toml     non-secret settings only
models/staging/<source>/        sources.yml and staging models for the loaded tables
paradime_schedules.yml          the schedule entry (or a schedule created through the API)
```

## Rules

- **No secret in code, files or this conversation.** dlt reads credentials from environment variables first. The user sets them in Paradime (**Settings → Environment Variables**, in both the **Code IDE** and **Bolt** sections). Never write `secrets.toml` with values, never ask the user to paste a key, and keep `.dlt/secrets.toml` and `.env` in `.gitignore`.
- **Development never writes to production schemas.** The pipeline picks its dataset from the run context (step 4).
- **Writes to the warehouse only after a yes.** A pipeline run creates schemas and tables. Show the user the command and where it loads before the first run in each environment.
- **Commits, pushes, pull requests and schedule deploys need the user's approval**, shown as they will happen.

## 1. Pin down the load

From the conversation, or by asking once:

- **Source**: what system, and which objects (tables, endpoints, sheets). How it authenticates (API token, OAuth client, database user, service account).
- **Destination**: the warehouse the dbt project uses. Find it from the `warehouse-metadata` skill or `adapterType` in the `discovery-metadata` skill. dlt has destinations for Snowflake, BigQuery, Databricks, Redshift, Postgres, DuckDB, MotherDuck and others.
- **Freshness**: how often it must load, and whether the dbt build should run right after.
- **History**: full reload each run, or only new and changed rows (needs an `updated_at`-style column or an incremental API parameter, and a primary key).

Pick the source code to start from, in this order:

| Source | Start from |
| - | - |
| A REST API with JSON responses | dlt's REST API source: `dlt init rest_api <destination>`, configured declaratively with `rest_api_source({...})` |
| A SQL database (Postgres, MySQL, SQL Server and 30+ others) | `dlt init sql_database <destination>`, with `sql_database().with_resources(...)` |
| Files in S3, GCS, Azure or a local folder (CSV, JSONL, Parquet) | `dlt init filesystem <destination>` |
| A SaaS tool with a dlt verified source (for example Google Sheets, HubSpot, Stripe, Salesforce, Notion, Airtable, Asana, Jira) | `dlt init <source> <destination>`; the list is at https://dlthub.com/docs/dlt-ecosystem/verified-sources |
| Anything else | A custom `@dlt.resource` that yields dicts, in the same pipeline file |

Read [references/sources.md](references/sources.md) for the code for each, incremental loading and write dispositions.

## 2. Set up the Python project

At the dbt project root (where `dbt_project.yml` is), create `pyproject.toml` from [assets/pyproject.toml](assets/pyproject.toml): Poetry with `package-mode = false`, Python `>=3.11,<3.13`, and `dlt` with the destination's extra (`dlt[snowflake]`, `dlt[bigquery]`, ...). Pin exact versions. Bolt runs schedule commands from the dbt project root, so Poetry must find the file there.

Then, in the Code IDE terminal or a local checkout:

```bash
poetry install                      # writes poetry.lock: commit it
mkdir -p python_dlt && cd python_dlt
poetry run dlt init <source> <destination>
```

`dlt init` writes a sample pipeline, the source code for verified sources, a `.dlt/` folder with `config.toml` and `secrets.toml`, and a `.gitignore`. Leave `secrets.toml` empty: credentials come from environment variables.

## 3. Name the credentials, and have the user set them

dlt maps a `secrets.toml` key to an environment variable by capitalizing it and replacing each `.` with `__`:

| `secrets.toml` key | Environment variable |
| - | - |
| `sources.pipedrive.pipedrive_api_key` | `SOURCES__PIPEDRIVE__PIPEDRIVE_API_KEY` |
| `destination.snowflake.credentials.password` | `DESTINATION__SNOWFLAKE__CREDENTIALS__PASSWORD` |
| `destination.bigquery.credentials.private_key` | `DESTINATION__BIGQUERY__CREDENTIALS__PRIVATE_KEY` |

Write the user a table of every variable the pipeline needs, with what goes in each and where to find it, but no values. They set each one in Paradime under **Settings → Environment Variables**, in the **Code IDE** section (development) and the **Bolt** section (production), with different destination users or schemas for each if they keep them apart. On the Enterprise plan the Administration API can set them too, but the values would pass through this session, so leave secrets to the user.

When a value is missing, dlt prints every key it tried (`In Environment Variables key DESTINATION__SNOWFLAKE__CREDENTIALS__PASSWORD was not found.`): use that list to name the variable exactly.

The destination user needs to create schemas and tables. Give it its own role, separate from the dbt and DinoAI agent roles.

## 4. Write the pipeline

Start from [assets/pipeline_template.py](assets/pipeline_template.py). It holds the parts every pipeline here needs:

- **Dataset by environment.** Bolt sets `PARADIME_SCHEDULE_RUN_ID` on scheduled runs. With it, load into the production dataset (`stripe_raw`); without it, into a development dataset prefixed with `DEV_SCHEMA_PREFIX`, a variable the user sets in the Code IDE section only. Fail loudly if neither is set.
- **Stable pipeline name.** dlt keeps incremental state in a `_dlt_pipeline_state` table at the destination and restores it when the working directory is empty, as it is on every Bolt run. The state is found by pipeline name, destination and dataset, so never change them casually.
- **Incremental and merge** where the source allows it, so each run loads only new and changed rows and updates them in place.
- **Print the load info**, so the Bolt run log shows what was loaded.

## 5. Run it in development

Show the user the command and the development dataset it will write to, then run it in the Code IDE terminal (or let the user run it):

```bash
poetry run python python_dlt/<name>_pipeline.py
```

Check the result with the `warehouse-metadata` skill (the tables exist in the development dataset, with the expected columns) and one count per table through the `sql-query` skill. Run it a second time: an incremental pipeline should load few or no rows, and a merge should not duplicate any.

## 6. Add the dbt side

- `models/staging/<source>/sources.yml`: one source per dlt dataset, `schema` set to the production dataset, one table per loaded table. dlt lowercases and snake-cases names, adds `_dlt_id` to every row, puts nested lists in child tables named `<parent>__<field>`, and adds its own `_dlt_loads`, `_dlt_version` and `_dlt_pipeline_state` tables, which stay out of `sources.yml`.
- A staging model per table that renames and casts, built with `{{ source('<source>', '<table>') }}`.
- Source freshness on a load timestamp, so the `discovery-metadata` skill and Bolt can see a stale load.

## 7. Schedule it

Hand the `bolt-create-pipeline` skill a schedule whose commands are:

```
poetry env use python3
poetry install
poetry run python python_dlt/<name>_pipeline.py
dbt build --select source:<source>+
```

and the Bolt environment variable `POETRY_VIRTUALENVS_CREATE=true`. In Bolt, `poetry install` otherwise installs into the Python environment that runs dbt, and dlt's dependencies can clash with dbt's (Paradime documents `AttributeError: REF` from `sqlglot`); the two lines give Poetry its own environment. If the schedule runs only the pipeline, the alternative Paradime documents is pinning `sqlglot` with its `c` extra in `pyproject.toml`.

Put the dbt build in the same schedule when it should run only after a successful load, or in a separate schedule triggered when this one completes. After the first scheduled run, use `bolt-pipeline-status` to read its logs.

## 8. Let an agent watch it

The load is a good job for a DinoAI agent: after each run, check row counts and freshness of the loaded tables, compare with the usual volume, and post to Slack only when something is off. The `dinoai-agents` skill has the pattern ([its use cases](../dinoai-agents/references/use-cases.md), "Freshness and load watcher", and [its example](../dinoai-agents/assets/freshness-watchdog.yml)).

## When something fails

| Symptom | Cause and fix |
| - | - |
| `... key ... was not found` | A credential variable is missing in that section (Code IDE or Bolt) or misnamed. Use dlt's list of tried keys. |
| `AttributeError: REF` when importing `sqlglot`, only in Bolt | Dependency clash with dbt's environment. Step 7: `POETRY_VIRTUALENVS_CREATE=true` and `poetry env use python3`. |
| `Command not found: poetry` | Poetry is missing in that environment: `pip install poetry`. |
| Every run reloads everything | The pipeline name, destination or dataset changed, so dlt found no state; or the resource has no incremental cursor. |
| Duplicate rows | The resource appends: set `write_disposition` to `merge` with a `primary_key`, or `replace` for small tables. |
| Development data in production | `PARADIME_SCHEDULE_RUN_ID` logic missing, or `DEV_SCHEMA_PREFIX` set in the Bolt section. |
| Tables exist but are empty | Wrong object, sheet or endpoint name, or the source user cannot read it. |
