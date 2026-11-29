# The React template: configuration, typed data and code map

Read this when filling in `src/config.ts`, when the build or the app reports an error, or when adding a component.

## src/config.ts

One exported object, `app`, typed as `AppConfig` (`src/lib/types.ts`). With `dataset: null` the app derives a layout from the first dataset in the manifest (a line over the first date column, a ranking over the first text column, sums of the first numeric columns). That exists to check that data loads and the build passes; replace it before handover. The file carries a full commented example.

| Key | Meaning |
| - | - |
| `title` | The main finding. Page heading and browser tab title. |
| `summary` | One or two sentences under the title. |
| `dataset` | The main dataset: the filters are built from its columns. |
| `dateColumn` | A `date` or `datetime` column of the main dataset. Draws From and To selects over the periods present. |
| `filters` | Text columns of the main dataset, each drawn as a checkbox group. Nothing ticked means all. |
| `kpis` | Up to four headline numbers. |
| `charts` | Charts in page order. The first is full width, the rest two per row. |
| `table` | `{}` for a table of the main dataset, `{ dataset, title, columns, formats, pageSize }` to control it, `null` for none. |
| `locale` | Locale for numbers and dates. Default `en`. |

A filter applies to every dataset that has a column with the same name. A chart whose dataset lacks the column is left unfiltered and says so under the chart ("Not affected by the filter on region"). Name shared dimensions identically across queries so one filter drives every chart.

Headline number (`KpiConfig`): `label`, then either `column` with `agg` (`sum` default, `avg`, `min`, `max`, `count`, `last`) or `numerator` and `denominator` for a ratio; optional `dataset`, `format`, `note`.

Chart (`ChartConfig`):

| Key | Meaning |
| - | - |
| `type` | `line`, `bar`, `hbar` or `scatter`. |
| `title`, `subtitle` | The finding; the unit, grain and time range. Both required by the type. |
| `x`, `y` | Columns. `y` must be numeric. For `hbar`, `x` is the category. |
| `series` | Optional column splitting `y` into coloured series. Up to four colours; `Other` and anything past the fourth are grey. |
| `dataset` | Defaults to the main dataset. |
| `format` | Format of `y`: `number`, `number:1`, `integer`, `compact`, `currency:USD`, `percent` (value is a ratio), `percent-whole`. `xFormat` does the same for a scatter's x axis. |
| `xLabel`, `yLabel` | Axis titles. Give them for scatter plots and histograms. |
| `label` | Scatter: column naming each point in the tooltip. |
| `top` | `hbar` without a series: bars kept after sorting. Default 15. |
| `stack` | `bar` with a series: `'normalize'` for 100% bars. Bars with a series are always stacked. |
| `note` | A caveat under the chart. |

Line and bar charts sum `y` over the filtered rows to the grain of `x` (and `series`), which is right for additive measures only. Lines with a series are named at their right-hand end. Single-series bars carry their values when there are 15 or fewer. Series colours are assigned from the unfiltered data, so a series keeps its colour when a filter hides the others.

## Typed data loading

`src/lib/data.ts` is the only place that reads files:

- `loadManifest()` fetches `data/manifest.json` and checks each entry field by field into a `DatasetMeta`. Unknown column types become `string`; file paths that are not plain relative paths are replaced with the default `data/<name>.csv`.
- `loadDataset(name, meta)` fetches the CSV and SQL, parses the CSV with `src/lib/csv.ts` (quoted fields, doubled quotes, line breaks inside quotes), and applies each column's manifest type with `coerce()`. A cell becomes `number`, `boolean`, `string` or `null`. Dates stay ISO strings (`2026-03-01`), which sort correctly as text and are formatted in UTC.
- `Dataset.truncated` is true when the manifest says so or the row count reached `row_limit`.
- `missingColumns(dataset, [...])` is how a component checks its columns exist before drawing; `ChartCard` shows an error state instead of a broken chart.

For compile-time safety on a specific dataset, declare its row type and narrow once at the boundary:

```ts
interface RevenueRow { month: string; region: string; revenue: number; orders: number }
const rows = datasets.revenue_by_month_region.rows as unknown as RevenueRow[];
```

Do that only after checking `missingColumns` is empty and with the manifest's types in front of you; a `number` column can still hold `null`.

## Escaping

React escapes every value it renders as text, and Recharts draws its labels through React as SVG text, so a value from a CSV is shown literally. The template never uses `dangerouslySetInnerHTML`; do not introduce it, and do not build `href`, `src` or `style` strings from data values. The production build also carries a Content Security Policy (added by `vite.config.ts` at build time) that allows scripts and network requests only from the app's own origin.

## Messages the app shows

| Message | Cause | Fix |
| - | - | - |
| "No data yet" | The manifest lists no datasets. | Fetch the datasets, then `npm run dev` or `npm run build` again (both re-run the sync). |
| "The data could not be loaded" | A file listed in the manifest is not in `public/data/`. | `npm run sync-data`; it stops with the name of a missing CSV. |
| "Not in data/manifest.json: ..." | `config.ts` names a dataset that was not fetched. | Fix the name or fetch it. |
| "Column not in dataset ..." | A chart names a column the CSV does not have. | Compare with the manifest's `columns`. |
| "Incomplete data: ..." | A dataset is truncated. | Aggregate further in the SQL and fetch again. |
| "No rows match these filters." / "The query returned no rows." | Filters, or the query itself, leave no rows. | The second one means the query needs checking. |

## Code map

| File | Does |
| - | - |
| `src/App.tsx` | Loads the data, holds the filter state, lays out the page: title, "data as of", warnings, filters, headline numbers, charts, table, data footer. |
| `src/lib/types.ts` | Manifest, dataset, config and filter types. |
| `src/lib/data.ts`, `csv.ts` | Loading and typing the files. |
| `src/lib/aggregate.ts` | `applyFilters`, `kpiValue`, `pivot`, `normalize`, `seriesOrder`. |
| `src/lib/format.ts` | Numbers (full and abbreviated) and dates in UTC. |
| `src/lib/palette.ts` | The four series colours plus grey, and their assignment. |
| `src/components/ChartCard.tsx` | The frame of every chart, and the empty, truncated and error states. |
| `src/components/TimeSeriesChart.tsx`, `BarChartView.tsx`, `ScatterChartView.tsx` | The Recharts charts. |
| `src/components/Filters.tsx`, `KpiTile.tsx`, `DataTable.tsx`, `DataFooter.tsx` | Filters, tiles, the sortable paged table, and the per-dataset facts and SQL. |
| `src/styles.css` | Colour tokens for light and dark (follows the system setting) and the layout. |
| `scripts/sync-data.mjs` | Copies the datasets named in the manifest into `public/`. |
| `vite.config.ts` | Relative base path and the build-time Content Security Policy. |

To add a chart type, write a component beside the existing ones that takes `{ chart, dataset, rows }`, add the type to `ChartConfig`, and add a branch in `ChartCard`. Reuse `pivot`, `seriesColours` and the formatters. Keep the "data as of" line, the truncation banner and the data footer.

## Versions

`package.json` pins exact versions, installed from the npm registry, and `package-lock.json` pins everything beneath them; install with `npm ci`.

| Package | Version |
| - | - |
| react, react-dom | 19.3.1 |
| recharts | 3.11.2 |
| vite | 8.4.0 |
| @vitejs/plugin-react | 6.3.0 |
| typescript | 7.0.2 |
| @types/react, @types/react-dom | 19.3.3, 19.3.0 |

Vite 8.4.0 needs Node.js 20.19 or later, or 22.12 or later. If you change a version, change it in `package.json`, run `npm install` to rewrite the lock file, and run `npm run build` before handing over. If the project is renamed in `package.json`, run `npm install` once so the lock file matches.
