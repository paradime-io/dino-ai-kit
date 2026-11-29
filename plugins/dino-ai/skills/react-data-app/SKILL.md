---
name: react-data-app
description: Creates a React app from SQL query results obtained through Paradime. Produces a Vite, React and TypeScript project with a charting library, typed loading of the dataset files, filters, headline number tiles, charts, a sortable table, and a build that outputs static files to host anywhere. Use when the user says "build a React app", "make a web app for this data", "a dashboard I can host as a static site", "embed these charts in our front end", "TypeScript data app", or asks for an interactive, deployable front end over warehouse or dbt model data. Not for a single shareable chart or static dashboard file (use data-visualization), not for a Python app (use streamlit-app), not for just running a query (use sql-query), and not for finding tables and columns (use discovery-metadata or warehouse-metadata).
license: Paradime Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# React app from data

Build a React app the user can run, extend and deploy as static files: filters, headline numbers, charts and a table, reading query results that were fetched through Paradime.

## How the data gets there

The kit has no warehouse credentials, and Paradime has no API endpoint that takes SQL and returns rows. A query runs through the Paradime MCP tool `run_sql_query` or through a DinoAI agent session, and both return at most 1,000 rows. So the app is built on **dataset snapshots**: for each query, `queries/<name>.sql`, `data/<name>.csv`, and an entry in `data/manifest.json` (rows, column types, `fetched_at`, `row_limit`, `truncated`, `backend`).

The app reads those files, copied into its static assets at build time. It never embeds a Paradime API key or a warehouse credential, and the browser never queries the warehouse: anything shipped to a browser is readable by every visitor, so a credential there would be public. Tell the user what that means:

- The app shows data as of the fetch time printed under its title. It is not live, and its filters work on the rows already fetched.
- "Refresh" means running the saved queries again through Paradime (by you on request, by `refresh_data.sh`, or on a schedule the user sets up), then rebuilding and redeploying.

If the user asks for live queries from the browser, say plainly that this kit does not build that, and offer the snapshot app with a scheduled refresh.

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
- Who uses it and where it will be hosted (a static host, inside an existing site, opened locally).
- The measures and their definitions, the time range and grain.
- **Which filters they need.** Every filter is a column the data must be grouped by, and each one multiplies the row count against a 1,000-row cap. Two or three filters is typical.

Check Node.js is available (`node --version`): the template needs 20.19 or later, or 22.12 or later.

### 2. Find the tables

Use the `discovery-metadata` skill (dbt models, columns, descriptions) or `warehouse-metadata` (schemas and tables in the warehouse). Prefer mart models over raw tables.

### 3. Create the project from the template

```bash
cp -R "<this skill>/assets/template" "$PROJECT"
cd "$PROJECT" && npm ci
```

`PROJECT` is a new folder the user chose. The template is a complete Vite project: `package.json` and `package-lock.json` (exact versions), `tsconfig.json`, `vite.config.ts`, `index.html`, `src/` (typed loader, formatters, chart components, filters, table), `scripts/sync-data.mjs`, `refresh_data.sh`, `README.md`, `.gitignore`, and empty `queries/` and `data/`.

If `npm ci` fails with an HTTP 403 or a registry error, do not switch registries or disable checks: report it, since a package policy on the machine may be blocking the install.

### 4. Write aggregated SQL

The warehouse does the grouping; the app only filters and re-sums.

- **Main dataset**: grouped by the date grain and every filter column, with the additive measures: `month, region, channel, sum(net_revenue) as revenue, count(*) as orders`. Budget the rows first: 24 months x 5 regions x 4 channels = 480 fits; one more dimension with 10 values does not.
- **Side datasets** for charts at a different grain (a top-10 ranking, a histogram binned in SQL, a scatter with one row per entity). Reuse the filter column names where the dataset can carry them; a filter applies to every dataset that has a column of that name, and the app labels charts a filter does not reach.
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

Per column it prints type, null count, distinct count, minimum, maximum and samples. Use it to confirm filter columns have a manageable number of values, to get the real time range for subtitles, and to choose chart forms.

### 7. Choose the forms and fill in src/config.ts

| The reader wants to see | Data shape | In `config.ts` |
| - | - | - |
| Change over time | date column, measure, up to 4 series | chart `line` |
| Part of a whole | category, additive measure | chart `hbar`; over time, `bar` with `series` and `stack: 'normalize'` |
| Ranking | category with many values, measure | chart `hbar` with `top` |
| Distribution | bins and counts (binned in SQL) | chart `bar` with `xLabel` |
| Relationship | two measures per entity | chart `scatter` with `xLabel`, `yLabel` |
| A single number | measure summed or a ratio | an entry in `kpis` |
| Exact values | several columns | `table` |

Edit `PROJECT/src/config.ts`; it contains a commented example, and every key is in [references/app-structure.md](references/app-structure.md). Design rules, with the full guidance in [references/chart-design.md](references/chart-design.md):

- The title states the finding; the first headline number backs it. Filters change the numbers, so word the title to stay true under any filter or state it for the unfiltered data.
- Up to four headline numbers, then the main chart at full width, supporting charts, then the table.
- Every chart: a title that says what it shows, a subtitle with unit, grain and time range, a `format` on the measure.
- At most four coloured series; group the rest as `Other` in SQL.
- Keep the "Data as of" line, the truncation banner and the "Data" footer. They are how a reader knows what they are looking at.

Then update `PROJECT/README.md` so it names this app and its datasets.

### 8. Verify it builds and renders

```bash
cd "$PROJECT"
npm run build      # copies data/ into public/, type-checks, writes dist/
npm run preview    # serves dist/ on a local port
```

`npm run build` and `npm run dev` both run `scripts/sync-data.mjs` first, which copies the datasets named in `data/manifest.json` into `public/data/` and their SQL into `public/queries/`. Run `npm run sync-data` yourself after a fetch if a dev server is already running.

The build must finish without TypeScript errors. Then load the preview URL: in a browser if the session can, checking light and dark, phone width, one filter, and that the headline numbers match a total you compute from the CSV; otherwise fetch the page and `data/manifest.json` from the preview server to confirm both are served, and tell the user the rendering was not visually checked. Stop the preview server you started.

### 9. Hand over

Tell the user:

- The project path, `npm run dev` to work on it, and that `dist/` is the static site to host.
- The finding, and "data as of" the fetch time.
- That the app is a snapshot with no credentials in it, and how to refresh: ask you, or run `KIT=<kit root> ./refresh_data.sh` (uses the Paradime API route and the runner's own credentials) followed by `npm run build`, or schedule both. Scheduling options are in [references/datasets.md](references/datasets.md).
- Which filters affect which charts, and anything truncated, empty or unverified.

## Privacy and deployment

`data/`, the copies under `public/`, and `dist/` all contain the query results, which may be personal or commercial data. The template's `.gitignore` excludes all of them; leave that unless the user says the data may be committed. A deployed `dist/` serves the CSV files to anyone who can reach the site. Ask before deploying, publishing or uploading it anywhere, say what data it contains, and do not put it on a public host without the user's explicit yes. Never put a Paradime API key or warehouse credential in the project, in a `VITE_` environment variable, or in the host's build settings for the front end.

## Limits

- 1,000 rows per query result, through either backend. This bounds how many filter dimensions one dataset can carry.
- `run_sql_query` is documented for Snowflake, BigQuery, Databricks and Redshift.
- The API route needs an API key with the DinoAI agent API capability, and a workspace admin must have enabled the SQL Execution Tool (Settings, DinoAI).
- Filters cannot show anything that was not fetched: no drill-down to raw rows, no values outside the fetched range.
- Node.js 20.19 or later (or 22.12 or later) and access to the npm registry are needed to install and build.

## References

- [references/datasets.md](references/datasets.md): read when writing the SQL, when a fetch fails or is truncated, and for refresh and scheduling options.
- [references/chart-design.md](references/chart-design.md): read when choosing chart forms and when reviewing the running app.
- [references/app-structure.md](references/app-structure.md): read when filling in `src/config.ts`, on a build error or an error message in the app, or when adding a component.
