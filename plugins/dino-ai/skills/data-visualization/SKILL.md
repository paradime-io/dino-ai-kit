---
name: data-visualization
description: Builds charts and dashboards from SQL query results obtained through Paradime, delivered as one self-contained HTML file with the data inlined. Takes a question from one query and one chart up to a multi-chart dashboard with headline numbers, light and dark themes, accessible colours and a footer showing the SQL and when the data was fetched. Use when the user says "chart this", "plot", "graph", "visualize", "visualise", "show me a trend", "make a dashboard", "build a report I can share", "turn this query into a chart", or asks to see warehouse or dbt model data as a picture. Not for an interactive app with filters (use streamlit-app or react-data-app), not for just running a query and reading the rows (use sql-query), and not for finding which tables or columns exist (use discovery-metadata or warehouse-metadata).
license: Paradime Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# Data visualization

Turn a question into a chart or dashboard the user can open, read and pass on: one HTML file, built from query results fetched through Paradime.

## How the data gets there

The kit has no warehouse credentials, and Paradime has no API endpoint that takes SQL and returns rows. A query runs through the Paradime MCP tool `run_sql_query` or through a DinoAI agent session, and both return at most 1,000 rows. So the dashboard is built on **dataset snapshots**: for each query, `queries/<name>.sql`, `data/<name>.csv`, and an entry in `data/manifest.json` (rows, column types, `fetched_at`, `row_limit`, `truncated`, `backend`).

Tell the user what that means, in these terms:

- The dashboard shows data as of the fetch time printed on it. It is not live.
- The file holds the query results and nothing else: no Paradime API key, no warehouse credential, and it never contacts the warehouse.
- To refresh it, the saved queries are run again through Paradime and the file is rebuilt. You can do that on request, or the user can schedule it.

## Connect to Paradime

Use the first backend this session has. Never ask for warehouse credentials: Paradime holds the connection.

1. **Paradime MCP tools** (`run_sql_query`, under any server name): call them directly.
2. **Paradime API**: run the kit scripts. `KIT` is the kit root the session hook prints as
   `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above
   this file. `python3 "$KIT/scripts/paradime_api.py" check` must print `"ok": true` and
   list the capability this skill needs (the DinoAI agent API, used to run SQL through an agent).
3. Neither works: stop and use the `paradime-connect` skill.

## Workflow

### 1. Pin down the question and the reader

Find out, from the conversation or by asking once:

- The decision or question the chart serves, and the one sentence the reader should take away if the data supports it.
- Who reads it (an executive wants one number and one chart; an analyst wants the table too) and where (screen, shared file, slide).
- The measure and its definition (net or gross, which statuses count), the time range and grain, and the breakdowns.

If the user already has SQL or a named dataset, skip to step 3 with it.

### 2. Find the tables

Use the `discovery-metadata` skill (dbt models, columns, descriptions) or `warehouse-metadata` (schemas and tables in the warehouse) to pick the model and confirm column names. Prefer mart models (`fct_`, `dim_`) over raw tables: they are already cleaned and are faster to aggregate.

### 3. Write aggregated SQL, one query per chart grain

Because of the 1,000-row cap, the warehouse must do the grouping. Each query returns exactly the rows its chart draws: a monthly trend by region is `group by month, region` (24 x 5 = 120 rows), a ranking is `order by ... limit 15`, a histogram is binned in SQL, a headline number is a one-row query. Never fetch raw rows to aggregate later.

Read [references/datasets.md](references/datasets.md) for the worked example, the row-budget rule, top-N-plus-Other, and what cannot be re-summed (ratios, distinct counts). The `sql-query` skill owns how SQL is written for the warehouse dialect and how it is guarded; follow it.

Create a project folder (`PROJECT`, for example `./revenue-dashboard`) and save each statement as `PROJECT/queries/<name>.sql`, with a name that says what the rows are (`revenue_by_month_region`).

### 4. Fetch the datasets

Show the user the queries and get a yes before running them: they use warehouse compute, and the API route starts a DinoAI agent session.

- **MCP**: guard with `python3 "$KIT/scripts/sql_guard.py" check --file <file> --dialect <warehouse> --limit 1000 --limit-argument`, call `run_sql_query` with the guard's `sql` as `query` and its `limit.value` as `limit` (the tool refuses a `LIMIT` clause in the SQL), save the guard's `sql` as `<guarded.sql>` and the CSV the tool returns as `<result.csv>`, then
  `python3 "$KIT/scripts/dataset.py" --dir "$PROJECT" save --name <name> --sql-file <guarded.sql> --limit 1000 --csv-file <result.csv>`
- **API**: `python3 "$KIT/scripts/dataset.py" --dir "$PROJECT" fetch --name <name> --sql-file "$PROJECT/queries/<name>.sql" --limit 1000`

Then apply the truncation rule to every dataset: if its manifest entry has `truncated: true`, or `rows` equal to `row_limit`, it is incomplete. Do not chart it; aggregate further and fetch again. Details and failure handling are in [references/datasets.md](references/datasets.md).

### 5. Profile

```bash
python3 "$KIT/scripts/dataset.py" --dir "$PROJECT" profile --name <name>
```

It prints each column's type, null count, distinct count, minimum, maximum and samples. Use it to choose the form, to take the real time range for subtitles, and to catch surprises (a region column with 40 values, a measure that is all nulls) before drawing anything.

### 6. Choose the form from the data's shape

| The reader wants to see | Data shape | Spec `type` |
| - | - | - |
| Change over time | date column, measure, up to 4 series | `line` (`area` only when the parts sum to a total that matters) |
| Part of a whole | category, additive measure | `hbar` sorted by value; over time, `bar` with `normalize: true` |
| Ranking | category with many values, measure | `hbar`, top 10 to 15, ranked in SQL |
| Distribution | bins and counts (binned in SQL) | `bar` with an `x_label` |
| Relationship | two measures per entity | `scatter` with `x_label` and `y_label` |
| A single number | one row | an entry in `kpis` |
| Exact values | several columns | `table` |

No pie charts: the builder rejects them. Read [references/chart-design.md](references/chart-design.md) for the tie-breakers and the design rules (titles, colour, labels, number formats, what to leave out).

### 7. Write the spec and build

Write `PROJECT/dashboard.json`. Start from [assets/dashboard.example.json](assets/dashboard.example.json); every key is in [references/dashboard-spec.md](references/dashboard-spec.md). The rules the builder enforces or that you must apply:

- `title` is the main finding, checked against the data you fetched ("Revenue grew 18% over the last 12 months, led by EMEA"). Do not state a number you have not computed from the datasets.
- Headline first: up to four `kpis`, then the chart that carries the finding at full width, then supporting charts with `"width": "half"`, then a table.
- Every chart has a `title` that states what it shows as a finding and a `subtitle` with unit, grain and time range. The builder refuses a chart without a subtitle.
- Give every measure a `format` (`currency:USD`, `percent`, `integer`, `compact`).
- At most four coloured series per chart; name the remainder `Other` in SQL and it is drawn grey.

Validate, then build:

```bash
python3 "<this skill>/assets/build_dashboard.py" --spec "$PROJECT/dashboard.json" --dir "$PROJECT" --check
python3 "<this skill>/assets/build_dashboard.py" --spec "$PROJECT/dashboard.json" --dir "$PROJECT" --out "$PROJECT/dashboard.html"
```

Errors name the place in the spec (`charts[2].y: column 'revnue' is not in dataset ...`); fix and rerun. Treat warnings as work to do, not noise: a truncation warning means go back to step 3.

The builder handles the parts that are easy to get wrong by hand: it inlines the data as escaped JSON so no value from a CSV can run as script, pins the chart library to one exact CDN version with an integrity hash, adds a Content Security Policy, draws light and dark themes, labels lines at their ends and bars with their values, adds a "view the data" table under each chart, shows empty and truncated states, stamps "Data as of", and lists each dataset's SQL and fetch time in the footer. Do not write the HTML by hand, and do not edit the built file (its script is hash-locked); change the spec or the template and rebuild.

### 8. Verify

- Open `dashboard.html` in a browser if the session can, in light and dark, and at phone width. Check it against the review list at the end of [references/chart-design.md](references/chart-design.md).
- Without a browser, confirm the build printed `"ok": true` with no warnings left unexplained, and tell the user it was not visually checked.
- Re-read each title against its dataset. A title that claims more than the data shows is the most damaging defect a chart can have.

### 9. Hand over

Tell the user:

- The file path, and the finding in one sentence.
- "Data as of" the fetch time, and that the file is a snapshot with no credentials in it.
- How to refresh: ask you to re-run the saved queries and rebuild, or schedule it (options in [references/datasets.md](references/datasets.md)).
- Anything the reader must know to trust it: definitions, filters, a truncated or empty dataset, charts not visually verified.
- **If it should happen again**, every week or whenever a number moves, offer to turn it into a DinoAI agent that runs this analysis on a schedule and posts it to Slack (the `dinoai-agents` skill, which has a weekly digest and an anomaly investigator to start from).

## Privacy and sharing

The HTML file contains the query results. Before the first fetch, add `data/` and `dashboard.html` to the project's `.gitignore` unless the user says the data may be committed. Ask before publishing, uploading, emailing or deploying the file anywhere, and say what data it holds. Select aggregates, not row-level personal data, whenever the chart allows it.

## Limits

- 1,000 rows per query result, through either backend.
- `run_sql_query` is documented for Snowflake, BigQuery, Databricks and Redshift.
- The API route needs an API key with the DinoAI agent API capability, and a workspace admin must have enabled the SQL Execution Tool (Settings, DinoAI).
- The built page needs network access to `cdn.jsdelivr.net` for the chart library. Without it the page still opens and shows every chart's data as a table.
- A dashboard has no filters. For filters, drill-down or more datasets than fit on one page, use `streamlit-app` or `react-data-app`.

## References

- [references/datasets.md](references/datasets.md): read when writing the SQL, when a fetch fails or is truncated, and for refresh and scheduling options.
- [references/chart-design.md](references/chart-design.md): read when choosing chart forms and when reviewing the rendered page.
- [references/dashboard-spec.md](references/dashboard-spec.md): read when writing `dashboard.json`, on a builder error, or before changing the template; it also explains how untrusted values are escaped.
