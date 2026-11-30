# Data app (Streamlit)

A Streamlit app over query results fetched through Paradime.

## What this app is

- It reads files: `data/manifest.json` and the CSV files it lists. Each CSV is the result of one query in `queries/`.
- It shows the data **as of the fetch time** printed under the title. It is not live.
- It holds no Paradime API key and no warehouse credential, and it never queries the warehouse. Filters work on the rows already in the files.
- Each query result is limited to 1,000 rows by Paradime, so the queries aggregate in the warehouse (for example to month and region). If a dataset reaches its row limit the app shows an "Incomplete data" warning.

```
app.py              the app; the APP block at the top says what it shows
requirements.txt    pinned dependencies
queries/<name>.sql  the SQL behind each dataset
data/<name>.csv     the results (not committed to git by default)
data/manifest.json  rows, column types, fetch time and row limit per dataset
refresh_data.sh     re-runs every query through Paradime
```

## Run it

Python 3.11 or later.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501. With no files in `data/` it says so and stops.

## Refresh the data

Refreshing means running the saved queries again through Paradime and replacing the files in `data/`. The app picks up replaced files on the next interaction, or with the "Reload data files" button in the sidebar. That button re-reads the files; it does not run a query.

Three ways to do it:

1. **Ask your coding agent** (with the Paradime DinoAI Kit installed): "refresh the data for this app". It re-runs each file in `queries/` through Paradime and rewrites `data/`.
2. **Run the script** on a machine that has the kit and Paradime API credentials (`paradime login`, or the `PARADIME_API_ENDPOINT`, `PARADIME_API_SECRET`, `PARADIME_WORKSPACE_UID` environment variables):
   ```bash
   KIT=/path/to/the/kit ./refresh_data.sh
   ```
   Each query is run by a DinoAI agent in your workspace and uses warehouse compute.
3. **Schedule it**: run the script from your own scheduler or CI with the API key in that system's secret store, or set up a Bolt schedule in Paradime that runs a DinoAI agent to do the same. Then redeploy or restart the app so it reads the new files.

After a refresh, check the app for an "Incomplete data" warning. Data grows; a query that fitted under 1,000 rows may stop fitting, and then its SQL needs a coarser grain.

## Change what it shows

Edit the `APP` block at the top of `app.py`: the title (state the finding), the main dataset, the date column and filter columns, the headline numbers, the charts and the table. To add a dataset, add `queries/<name>.sql`, fetch it, and refer to it with `"dataset": "<name>"` in a chart or headline number.

Filters re-sum rows, which is only correct for measures that add up (revenue, order counts). For a ratio, give the headline number a `numerator` and a `denominator` column. A distinct count (customers) cannot be re-summed: fetch it at the grain you show it.

## Privacy and deployment

- `data/` is in `.gitignore` because query results can hold personal or commercial data. Remove those lines only if the data may live in the repository.
- A deployed copy of this app includes the files in `data/`. Anyone who can open the app can see that data, so put it behind the access control your organisation requires.
- Do not add credentials to this project. The app does not need any.
