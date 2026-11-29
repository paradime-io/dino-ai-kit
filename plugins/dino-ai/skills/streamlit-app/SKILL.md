---
name: streamlit-app
description: Creates a runnable Streamlit app from SQL query results obtained through Paradime. Produces a project with app.py, pinned requirements, a README, the saved queries and the dataset files, with sidebar filters, headline number tiles, charts, a table and a documented way to refresh the data. Use when the user says "build a Streamlit app", "make a data app in Python", "I want an interactive dashboard with filters", "let people slice this data", "turn this query into an app", or asks for an internal tool over warehouse or dbt model data and prefers Python. Not for a single shareable chart or static dashboard file (use data-visualization), not for a React or TypeScript front end (use react-data-app), not for just running a query (use sql-query), and not for finding tables and columns (use discovery-metadata or warehouse-metadata).
license: Paradime Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# Streamlit app from data

Build a Streamlit app the user can run and hand to colleagues: filters in the sidebar, headline numbers, charts, a table, all reading query results that were fetched through Paradime.

## How the data gets there

The kit has no warehouse credentials, and Paradime has no API endpoint that takes SQL and returns rows. A query runs through the Paradime MCP tool `run_sql_query` or through a DinoAI agent session, and both return at most 1,000 rows. So the app is built on **dataset snapshots**: for each query, `queries/<name>.sql`, `data/<name>.csv`, and an entry in `data/manifest.json` (rows, column types, `fetched_at`, `row_limit`, `truncated`, `backend`).

The app reads those files. It never embeds a Paradime API key or a warehouse credential, and the Streamlit server never queries the warehouse. Tell the user what that means:

- The app shows data as of the fetch time printed under its title. It is not live, and its filters work on the rows already fetched.
- "Refresh" means running the saved queries again through Paradime (by you on request, by `refresh_data.sh`, or on a schedule the user sets up) and reloading or redeploying the app.

If the user needs live queries against the warehouse from the app, say plainly that this kit does not build that, and offer the snapshot app with a scheduled refresh.

## Connect to Paradime

Use the first backend this session has. Never ask for warehouse credentials: Paradime holds the connection.

1. **Paradime MCP tools** (`run_sql_query`, under any server name): call them directly.
2. **Paradime API**: run the kit scripts. `KIT` is the kit root the session hook prints as
   `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above
   this file. `python3 "$KIT/scripts/paradime_api.py" check` must print `"ok": true` and
   list the capability this skill needs (the DinoAI agent API, used to run SQL through an agent).
3. Neither works: stop and use the `paradime-connect` skill.

## Workflow

### 1. Pin down the question, the users and the filters

Find out, from the conversation or by asking once:

- What people will use the app to decide or look up, and the one finding it should lead with.
- Who uses it and how it will be run (on their laptop, on an internal server).
- The measures and their definitions, the time range and grain.
- **Which filters they need.** This shapes the SQL: every filter is a column the data must be grouped by, and each one multiplies the row count against a 1,000-row cap. Two or three filters is typical. Push back on a long list.

### 2. Find the tables

Use the `discovery-metadata` skill (dbt models, columns, descriptions) or `warehouse-metadata` (schemas and tables in the warehouse). Prefer mart models over raw tables.

### 3. Create the project from the template

```bash
cp -R "<this skill>/assets/template" "$PROJECT"
```

`PROJECT` is a new folder the user chose (for example `./revenue-app`). The template is a complete app: `app.py`, `requirements.txt` (pinned), `README.md`, `refresh_data.sh`, `.gitignore` (keeps `data/` out of git), `.streamlit/config.toml`, and empty `queries/` and `data/`.

### 4. Write aggregated SQL

The warehouse does the grouping; the app only filters and re-sums. Design the datasets around the filters:

- **Main dataset**: grouped by the date grain and every filter column, with the additive measures. For example `month, region, channel, sum(net_revenue) as revenue, count(*) as orders`. Budget the rows first: 24 months x 5 regions x 4 channels = 480 fits; one more dimension with 10 values does not.
- **Side datasets** for charts at a different grain (a top-10 ranking, a histogram binned in SQL, a scatter with one row per entity). Give them the same filter column names where they can carry them, since a filter applies to every dataset that has a column of that name.
- **Ratios**: fetch numerator and denominator columns. **Distinct counts**: fetch at the exact grain shown; they cannot be re-summed under filters.

Read [references/datasets.md](references/datasets.md) for the worked example and rules. The `sql-query` skill owns SQL dialects and the guard. Save each statement as `PROJECT/queries/<name>.sql`.

### 5. Fetch the datasets

Show the user the queries and get a yes before running them: they use warehouse compute, and the API route starts a DinoAI agent session.

- **MCP**: guard with `python3 "$KIT/scripts/sql_guard.py" check --file <file> --dialect <warehouse> --limit 1000 --limit-argument`, call `run_sql_query` with the guard's `sql` as `query` and its `limit.value` as `limit` (the tool refuses a `LIMIT` clause in the SQL), save the guard's `sql` as `<guarded.sql>` and the CSV the tool returns as `<result.csv>`, then
  `python3 "$KIT/scripts/dataset.py" --dir "$PROJECT" save --name <name> --sql-file <guarded.sql> --limit 1000 --csv-file <result.csv>`
- **API**: `python3 "$KIT/scripts/dataset.py" --dir "$PROJECT" fetch --name <name> --sql-file "$PROJECT/queries/<name>.sql" --limit 1000`

Apply the truncation rule to every dataset: `truncated: true`, or `rows` equal to `row_limit`, means incomplete. Drop a filter dimension, coarsen the grain or shorten the range, and fetch again.

### 6. Profile

```bash
python3 "$KIT/scripts/dataset.py" --dir "$PROJECT" profile --name <name>
```

Per column it prints type, null count, distinct count, minimum, maximum and samples. Use it to confirm the filter columns have a sensible number of values (a multi-select with 400 options is a search box, not a filter), to get the real time range, and to choose chart forms.

### 7. Choose the forms and fill in APP

| The reader wants to see | Data shape | In `APP` |
| - | - | - |
| Change over time | date column, measure, up to 4 series | chart `line` |
| Part of a whole | category, additive measure | chart `hbar`; over time, `bar` with `series` and `"stack": "normalize"` |
| Ranking | category with many values, measure | chart `hbar` with `top` |
| Distribution | bins and counts (binned in SQL) | chart `bar` with `x_label` |
| Relationship | two measures per entity | chart `scatter` with `x_label`, `y_label` |
| A single number | measure summed or a ratio | an entry in `kpis` |
| Exact values | several columns | `table` |

Edit the `APP` block at the top of `PROJECT/app.py`; every key is in [references/app-config.md](references/app-config.md). Design rules, with the full guidance in [references/chart-design.md](references/chart-design.md):

- The title states the finding; the first headline number backs it. Because filters change the numbers, word the title so it stays true under any filter, or state it for the unfiltered data ("All regions: revenue grew 18% ...").
- Up to four headline numbers, then the main chart at full width, supporting charts, then the table.
- Every chart: a title that says what it shows, a subtitle with unit, grain and time range, a `format` on the measure.
- At most four coloured series; group the rest as `Other` in SQL.
- Leave the "Data as of" caption, the truncation warning and the "Data" section in place. They are how a reader knows what they are looking at.

Then update `PROJECT/README.md` so it names this app and its datasets.

### 8. Verify it runs

```bash
cd "$PROJECT" && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m py_compile app.py
.venv/bin/streamlit run app.py --server.headless true --server.port 8501
```

Confirm `http://localhost:8501/_stcore/health` answers `ok`, then check the page itself: open it in a browser if the session can, or run the app through Streamlit's test harness and assert there are no exceptions or error boxes:

```bash
.venv/bin/python -c "from streamlit.testing.v1 import AppTest; at = AppTest.from_file('app.py', default_timeout=60).run(); assert not at.exception and not at.error, (at.exception, at.error); print([m.value for m in at.metric])"
```

Compare the printed headline numbers with a total you compute from the CSV. Try one filter. Stop the server you started. If you could not install or run it, say so at handover instead of implying it was tested.

### 9. Hand over

Tell the user:

- The project path and the command to run it (`streamlit run app.py` inside the virtual environment).
- The finding, and "data as of" the fetch time.
- That the app is a snapshot with no credentials in it, and how to refresh: ask you, run `KIT=<kit root> ./refresh_data.sh` (uses the Paradime API route and the runner's own credentials), or schedule it. Scheduling options are in [references/datasets.md](references/datasets.md).
- Which filters affect which charts, and anything truncated, empty or unverified.

## Privacy and deployment

The project's `data/` folder holds query results, which may be personal or commercial data. The template's `.gitignore` excludes it; leave that unless the user says the data may be committed. A deployed app serves that data to everyone who can open it. Ask before deploying, publishing or sharing the project anywhere, say what data it contains, and do not deploy to a public host without the user's explicit yes. Never add a Paradime API key or warehouse credential to the project, to `.streamlit/secrets.toml`, or to a deployment's settings: the app does not use one.

## Limits

- 1,000 rows per query result, through either backend. This bounds how many filter dimensions one dataset can carry.
- `run_sql_query` is documented for Snowflake, BigQuery, Databricks and Redshift.
- The API route needs an API key with the DinoAI agent API capability, and a workspace admin must have enabled the SQL Execution Tool (Settings, DinoAI).
- Filters cannot show anything that was not fetched: no drill-down to raw rows, no values outside the fetched range.
- The template needs Python 3.11 or later and installs from PyPI.

## References

- [references/datasets.md](references/datasets.md): read when writing the SQL, when a fetch fails or is truncated, and for refresh and scheduling options.
- [references/chart-design.md](references/chart-design.md): read when choosing chart forms and when reviewing the running app.
- [references/app-config.md](references/app-config.md): read when filling in `APP`, when the app shows an error message, or when extending the code.
