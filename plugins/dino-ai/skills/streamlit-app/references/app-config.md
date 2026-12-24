# The Streamlit template: configuration and code map

Read this when filling in the `APP` block of `app.py`, when the app shows an error, or when the user wants something the block cannot express.

## The APP block

`app.py` starts with one dictionary, `APP`. The rest of the file reads it. With `"dataset": None` the app derives a layout from the first dataset in the manifest (a line over the first date column, a ranking over the first text column, sums of the first numeric columns). That automatic layout exists to check that data loads; replace it before handover.

| Key | Meaning |
| - | - |
| `title` | The main finding. Page heading and browser tab title. |
| `summary` | One or two sentences under the title. |
| `dataset` | The main dataset: the sidebar filters are built from its columns. |
| `date_column` | A `date` or `datetime` column of the main dataset. Draws a period range slider over the periods present. `None` for no period filter. |
| `filters` | Text columns of the main dataset, each drawn as a multi-select. Nothing selected means all. |
| `kpis` | Up to four headline numbers (below). |
| `charts` | Charts in page order. The first is full width, the rest two per row. |
| `table` | `{}` for a table of the main dataset with every column, `{"dataset": ..., "columns": [...], "formats": {"revenue": "currency:USD"}, "title": ...}` to control it, `None` for no table. |

A filter applies to every dataset that has a column with the same name, and is ignored for datasets that do not. Name shared dimensions identically across queries (`region`, `month`) so one filter drives every chart, and tell the user which charts a filter does not affect.

### Headline numbers

```python
{"label": "Net revenue (USD)", "column": "revenue", "agg": "sum", "format": "currency:USD"}
{"label": "Refund rate", "numerator": "refunded_orders", "denominator": "orders", "format": "percent"}
{"label": "Active customers, latest month", "dataset": "customers_by_month", "column": "customers", "agg": "last"}
```

`agg` is `sum` (default), `avg`, `min`, `max`, `count` or `last`. They are computed on the filtered rows. Use `numerator` and `denominator` for any ratio, so it is recomputed from its parts instead of averaged.

### Charts

```python
{"type": "line", "title": "...", "subtitle": "...", "x": "month", "y": "revenue", "series": "region", "format": "currency:USD"}
{"type": "hbar", "dataset": "top_customers", "title": "...", "subtitle": "...", "x": "customer", "y": "revenue", "format": "currency:USD", "top": 10}
{"type": "bar", "title": "...", "subtitle": "...", "x": "month", "y": "revenue", "series": "region", "stack": "normalize"}
{"type": "scatter", "dataset": "discount_vs_margin", "title": "...", "subtitle": "...", "x": "discount_pct", "y": "margin_pct", "series": "segment", "label": "customer", "format": "percent", "x_format": "percent", "x_label": "Average discount", "y_label": "Gross margin"}
```

| Key | Meaning |
| - | - |
| `type` | `line`, `bar`, `hbar` or `scatter`. |
| `title`, `subtitle` | The finding; the unit, grain and time range. |
| `x`, `y` | Columns. `y` must be numeric. For `hbar`, `x` is the category. |
| `series` | Optional column that splits `y` into coloured series. Up to four colours; `Other` and anything past the fourth are grey. |
| `dataset` | Defaults to the main dataset. |
| `format` | Format of `y`: `number`, `number:1`, `integer`, `compact`, `currency:USD`, `percent` (value is a ratio), `percent-whole`. `x_format` does the same for a scatter's x axis. |
| `x_label`, `y_label` | Axis titles. Give them for scatter plots and histograms. |
| `top` | `hbar` without a series: how many bars to keep after sorting. Default 15. |
| `stack` | `bar` with a series: `"normalize"` for 100% bars. Bars with a series are stacked by default. |

Line, bar and hbar charts sum `y` over the filtered rows to the grain of `x` (and `series`). That is right for additive measures only. Lines with a series are named at their right-hand end; single-series horizontal bars carry their values.

## Text and escaping

Streamlit's `st.title`, `st.subheader`, `st.caption`, `st.write` and metric labels read their argument as Markdown, where `$60 and $100` becomes a formula. The template passes every title, label and message through `plain()`, which escapes Markdown characters, and shows dataset facts and SQL with `st.text` and `st.code`, which display plain text. Values from the data reach the page only through chart marks, the dataframe grid and select options, none of which interpret markup.

Keep it that way when extending the app: do not pass `unsafe_allow_html=True`, and do not put a value from a dataset into `st.markdown` or `st.write` without `plain()`.

## Messages the app shows

| Message | Cause | Fix |
| - | - | - |
| "No data yet" | `data/manifest.json` is missing or lists no datasets. | Fetch the datasets into this project folder. |
| "Not in data/manifest.json: ..." | `APP` names a dataset that was not fetched. | Fix the name or fetch it. |
| "Column not in the dataset: ..." | A chart names a column the CSV does not have. | Compare with the `columns` in the manifest. |
| "Incomplete data: ..." | A dataset is truncated (`truncated` is true or `rows` reached `row_limit`). | Aggregate further in the SQL and fetch again. |
| "No rows match these filters." | The filters, or the query itself, leave no rows. | Expected under narrow filters; if it shows with no filter set, the query returned nothing. |

## Code map

| Function | Does |
| - | - |
| `load_manifest`, `read_dataset`, `load_frame` | Read the manifest and CSVs and apply the manifest's column types. The cache key includes the file's modification time, so replaced files are picked up. |
| `format_number`, `d3_format`, `format_period` | Number and date formatting for tiles, tables, axes and tooltips. |
| `sidebar_filters`, `apply_filters` | The period slider and multi-selects, and applying them to each dataset. |
| `kpi_value` | One headline number from the filtered rows. |
| `build_chart`, `render_chart` | Altair charts, with the empty and truncated states. |
| `render_table`, `render_data_footer` | The table and the "Data" section listing each dataset's facts and SQL. |
| `main` | Page order: title, "data as of", warnings, headline numbers, charts, table, data footer. |

When the user needs something `APP` cannot express (a second page, a custom calculation, a different chart), write it as normal Streamlit and Altair code in `app.py`, reusing `load_frame`, `apply_filters`, `format_number`, `PALETTE` and `plain`. Keep the three things that must not be lost: the "data as of" caption, the truncation warning, and the data footer.

## Versions

`requirements.txt` pins `streamlit==1.68.0`, `pandas==2.3.3`, `altair==6.2.2`, and two packages Streamlit depends on, `pillow==13.0.0` and `pyarrow==26.0.1`, so that the versions with security fixes are the ones installed. All are installed from PyPI. The template was run on Python 3.11 with exactly these. If you change a pin, reinstall into a fresh virtual environment and run the app before handing it over.
