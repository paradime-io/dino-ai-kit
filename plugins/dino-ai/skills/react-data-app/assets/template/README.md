# Data app (React)

A React app over query results fetched through Paradime. Vite, React and TypeScript, with Recharts for the charts. It builds to static files.

## What this app is

- It reads files: `data/manifest.json` and the CSV files it lists. Each CSV is the result of one query in `queries/`.
- It shows the data **as of the fetch time** printed under the title. It is not live.
- It holds no Paradime API key and no warehouse credential, and the browser never queries the warehouse. Filters work on the rows already in the files.
- Each query result is limited to 1,000 rows by Paradime, so the queries aggregate in the warehouse (for example to month and region). If a dataset reaches its row limit the app shows an "Incomplete data" warning.

```
src/config.ts         what the app shows: title, filters, headline numbers, charts, table
src/lib/              typed loading of the manifest and CSVs, formatting, aggregation, colours
src/components/       filters, headline tiles, charts, table, data footer
scripts/sync-data.mjs copies data/ and queries/ into public/ before dev and build
queries/<name>.sql    the SQL behind each dataset
data/<name>.csv       the results (not committed to git by default)
data/manifest.json    rows, column types, fetch time and row limit per dataset
refresh_data.sh       re-runs every query through Paradime
```

## Run it

Node.js 20.19 or later (or 22.12 or later).

```bash
npm ci            # installs the exact versions in package-lock.json
npm run dev       # development server with hot reload
npm run build     # type-checks, then writes static files to dist/
npm run preview   # serves dist/ locally to check the build
```

`npm run dev` and `npm run build` first run `scripts/sync-data.mjs`, which copies the datasets listed in `data/manifest.json` into `public/data/` and their SQL into `public/queries/`. With no datasets the app says "No data yet".

`dist/` is a complete static site with relative paths: host it from any folder of a static file server. It includes the data files.

## Refresh the data

Refreshing means running the saved queries again through Paradime, replacing the files in `data/`, and rebuilding.

1. Re-run the queries, one of:
   - **Ask your coding agent** (with the Paradime DinoAI Kit installed): "refresh the data for this app".
   - **Run the script** on a machine that has the kit and Paradime API credentials (`paradime login`, or the `PARADIME_API_ENDPOINT`, `PARADIME_API_SECRET`, `PARADIME_WORKSPACE_UID` environment variables):
     ```bash
     KIT=/path/to/the/kit ./refresh_data.sh
     ```
     Each query is run by a DinoAI agent in your workspace and uses warehouse compute.
2. `npm run build` and deploy `dist/` again (or restart `npm run dev`).

To do this on a schedule, run both steps from your own scheduler or CI with the API key in that system's secret store, or set up a Bolt schedule in Paradime that runs a DinoAI agent to refresh the files. The API key belongs to the job that fetches; it is never part of the app or the build.

After a refresh, check the app for an "Incomplete data" warning. Data grows; a query that fitted under 1,000 rows may stop fitting, and then its SQL needs a coarser grain.

## Change what it shows

Edit `src/config.ts`. It is typed (`AppConfig` in `src/lib/types.ts`), so `npm run build` fails on a misspelt key. To add a dataset, add `queries/<name>.sql`, fetch it, and refer to it with `dataset: '<name>'` in a chart or headline number.

Filters re-sum rows, which is only correct for measures that add up (revenue, order counts). For a ratio, give the headline number a `numerator` and a `denominator` column. A distinct count (customers) cannot be re-summed: fetch it at the grain you show it.

## Privacy and deployment

- `data/`, `public/data/`, `public/queries/` and `dist/` are in `.gitignore` because query results can hold personal or commercial data. Change that only if the data may live in the repository.
- A deployed `dist/` serves the data files to anyone who can reach the site. Put it behind the access control your organisation requires.
- Do not add credentials to this project or to `VITE_` environment variables. Anything in the bundle is readable by every visitor, and the app needs no credentials.
