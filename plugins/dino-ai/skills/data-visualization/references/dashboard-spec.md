# Dashboard spec and builder reference

Read this when writing `dashboard.json`, when `build_dashboard.py` reports an error, or when changing the HTML template.

## Builder

```bash
python3 "<this skill>/assets/build_dashboard.py" --spec "$PROJECT/dashboard.json" --dir "$PROJECT" --check
python3 "<this skill>/assets/build_dashboard.py" --spec "$PROJECT/dashboard.json" --dir "$PROJECT" --out "$PROJECT/dashboard.html"
```

| Flag | Meaning |
| - | - |
| `--spec` | The dashboard spec, a JSON file. Required. |
| `--dir` | Project folder holding `queries/` and `data/`. Default: the current folder. |
| `--out` | Output file. Default: `dashboard.html` in the project folder. |
| `--template` | Another HTML template. Default: `dashboard_template.html` next to the script. |
| `--check` | Validate the spec against the datasets and print warnings without writing a file. |

Python 3.11 or later, standard library only. Exit code 0 when built, 1 when the spec or data has errors (listed on standard error, one per line, with the path into the spec), 64 on bad usage. Warnings (truncated or empty datasets, too many series, a line chart over a text column) do not stop the build; read them and fix the cause.

## Spec

`assets/dashboard.example.json` is a complete example. Top level:

| Key | Required | Meaning |
| - | - | - |
| `title` | yes | The main finding. Becomes the page heading and the browser tab title. |
| `summary` | no | One or two sentences under the title with the number that backs the finding. |
| `locale` | no | Locale for number and date formatting, for example `en`, `en-GB`, `de`. Default `en`. |
| `kpis` | no | Headline number tiles, shown first. Keep to four or fewer. |
| `charts` | no | Charts and tables, in page order. At least one of `kpis` or `charts` must have an entry. |

The datasets the page needs are the ones the KPIs and charts name; each must be in `data/manifest.json`.

### KPI

| Key | Required | Meaning |
| - | - | - |
| `label` | yes | What the number is, with unit and period: "Net revenue, last 12 months (USD)". |
| `dataset`, `column` | yes | Where the number comes from. The column must be `integer` or `number`. |
| `agg` | no | How the column's rows become one number: `sum` (default), `avg`, `min`, `max`, `first`, `last`, `count`. With a one-row dataset any of them gives that row's value. |
| `format` | no | A number format (below). |
| `compare` | no | `{"column": "...", "label": "vs the 12 months before"}`. Shows the percentage change from that column to `column`, with an arrow and a sign. |
| `note` | no | A short caveat under the number. |

### Chart

| Key | Required | Meaning |
| - | - | - |
| `type` | yes | `line`, `area`, `bar`, `hbar`, `scatter` or `table`. |
| `dataset` | yes | Dataset name. |
| `title` | yes | The finding this chart shows. |
| `subtitle` | yes | Unit, grain and time range. The builder refuses a chart without one. |
| `x` | charts | The category, period or (scatter) numeric column. For `hbar` it is the category drawn down the side. |
| `y` | charts | The measure column, `integer` or `number`. A list of columns draws one series per column; use that only for measures in the same unit. |
| `series` | no | A column whose values split `y` into series. Not together with a list in `y`. |
| `format` | no | `{"x": "...", "y": "..."}`, formats below. |
| `width` | no | `half` puts two charts on a row on wide screens. Default full width. |
| `note` | no | A caveat under the chart. |
| `x_label`, `y_label` | no | Axis titles. Scatter falls back to the column names. |
| `stacked` | no | `true` stacks the series of a `bar` or `hbar`. |
| `normalize` | no | `true` stacks and rescales each bar to 100%, for share over time. |
| `sort` | no | `value` or `-value` orders the categories by their total, ascending or descending. Default: dates and numbers ascending, text in the order the SQL returned it. |
| `zero` | no | `true` starts a line chart's value axis at zero. Bars and areas always start at zero. |
| `value_labels` | no | `false` turns off the values drawn on the bars of a single-series chart with 15 bars or fewer. |
| `labels` | no | With a list in `y`: `{"column_name": "Display name"}`. |
| `label` | scatter | A column naming each point in the tooltip. |
| `columns` | table | List of column names, or of `{"column": "...", "label": "...", "format": "..."}`. Default: every column. |
| `limit` | table | Rows shown. Default 25. |

What each type draws:

- `line`: one line per series over `x` in order. Lines are named at their right-hand end; there is no legend.
- `area`: stacked filled lines. Use only when the series sum to a meaningful total.
- `bar`: vertical bars. Use for histograms (binned in SQL) and short time series. With `series` the bars are grouped, or stacked with `stacked` or `normalize`.
- `hbar`: horizontal bars for rankings and shares. The chart grows taller with the number of bars.
- `scatter`: one point per row.
- `table`: a formatted table.

Rows that share the same `x` and series are summed, so a dataset at a finer grain than the chart still draws, but only for additive measures.

The x axis is a list of the values present, evenly spaced. A missing month is not shown as a gap. Make the SQL return every period.

Series get the four palette colours in order of first appearance; a series named `Other` and any series after the fourth are grey.

### Formats

| Format | Example output | Notes |
| - | - | - |
| `number` | 1,234.57 | Up to two decimals. `number:1` fixes the decimals. Default for `number` columns. |
| `integer` | 1,235 | Default for `integer` columns. |
| `compact` | 1.2K | |
| `currency:USD` | $1,235 | Any ISO currency code. Whole units. |
| `percent` | 3.1% | The value is a ratio: 0.031. |
| `percent-whole` | 3.1% | The value is already in percent: 3.1. |
| `day`, `month`, `quarter`, `year`, `datetime` | Mar 3, 2026; Mar 2026; Q1 2026; 2026 | For `x` and table columns holding dates. Day and month order follow `locale` (`en-GB` gives 3 Mar 2026). |

Without a format, a `date` column whose values all fall on the first of a month is shown as months, other dates as days, and `datetime` as date and time. All in UTC. Axis ticks use the compact form of the chosen format; tooltips, bar labels, tables and KPI tiles use the full form.

## What the built file contains

One HTML file: the styles, the program that draws the page, and the data as a JSON block. The only network request is the chart library, Chart.js 4.4.1, from `cdn.jsdelivr.net` at that exact version. Offline, or where the CDN is blocked, the page shows a notice and every chart's data as a table instead.

The page footer lists each dataset with its row count, fetch time, row limit and the SQL, and the header carries "Data as of" with the fetch time.

## How untrusted values are kept from running

A value in a CSV (a customer name, a free-text field) is untrusted. Four layers stop it from becoming markup or script:

1. **The data is JSON in a non-executing block.** It is written into `<script type="application/json">`, which the browser never runs. The builder serialises with `json.dumps` and then writes `<`, `>` and `&` as the JSON escapes `<`, `>`, `&`. The HTML parser ends a script element at the first `</script` it sees, so with no `<` in the text a value such as `</script><script>alert(1)</script>` cannot close the block.
2. **The page writes text, not HTML.** The program reads the block with `JSON.parse` and creates every element with `document.createElement` and `textContent`. Charts are drawn on a canvas, where text is pixels. There is no `innerHTML` in the template; keep it that way when you edit it.
3. **Only the page title is written by the builder as HTML**, and it goes through `html.escape`. The template is filled in a single pass, so text inside the data that looks like a placeholder is not substituted.
4. **A Content Security Policy** in the page allows exactly two scripts: the pinned library URL and the inline program, identified by a SHA-256 hash the builder computes at build time. Any other script is refused by the browser. Network connections from script are closed (`default-src 'none'`), so the page cannot send its data anywhere. The library tag also carries a Subresource Integrity hash, so a changed file on the CDN does not run.

Because of layer 4, **editing the program inside the template is fine but editing the built HTML is not**: the hash is computed from the template at build time, and a hand-edited script in `dashboard.html` will be blocked. Change the template or the spec and rebuild.

## Changing the template

- Colours are CSS variables at the top of the template, defined once for light and once for dark. If you change a series colour, check it has at least 3:1 contrast against both `--surface` values and stays distinct from the others.
- To move to another Chart.js version, change `CHART_LIB_URL` and `CHART_LIB_SRI` in `build_dashboard.py` together. Compute the hash from the file itself: `curl -sL <url> | openssl dgst -sha384 -binary | openssl base64 -A`, prefixed with `sha384-`.
- A new chart type needs a branch in `renderChart` in the template and an entry in `CHART_TYPES` plus its validation in the builder.
