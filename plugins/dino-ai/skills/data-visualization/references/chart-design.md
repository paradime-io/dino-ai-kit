# Choosing a chart and making it read well

Read this after profiling a dataset and before writing a chart, and again when reviewing the rendered result.

## Start from the sentence

Write down the one sentence the reader should take away ("EMEA has closed most of the gap to the Americas"). That sentence is the chart's title. If you cannot write it, you are not ready to pick a form: look at the data again or ask the user what decision the chart supports.

## Decision table

Use the profile (`dataset.py profile`): column types and distinct counts decide the form.

| The reader wants to see | Data shape | Form | SQL grain |
| - | - | - | - |
| **Change over time** | 1 date column, 1 measure, optionally 1 category with up to 4 values | Line. Stacked area only when the parts sum to a meaningful total and the total is the point. | One row per period (and category). Every period present. |
| **Part of a whole** | 1 category, 1 additive measure | Horizontal bars sorted by value, share in the label. For a whole changing over time: stacked bars normalised to 100%, at most 4 parts plus Other. No pie. | One row per category, or per period and category. |
| **Ranking** | 1 category with many values, 1 measure | Horizontal bars, sorted, top 10 to 15, values on the bars. | Ranked and limited in SQL, optional Other row. |
| **Distribution** | 1 numeric column over many records | Histogram: vertical bars over equal bins, no gaps in meaning, axis titled with the unit. | Binned in SQL: one row per bin. |
| **Relationship** | 2 measures per entity, optionally 1 category | Scatter with both axes titled. | One row per entity, at most 1,000. |
| **A single number** | 1 row, 1 to 3 measures | KPI tile: the value, its unit and period in the label, optional change against a comparison. | A one-row query. |
| **Exact values, lookup** | Several columns the reader will scan or search | Table: numbers right-aligned and formatted, sorted by the column that matters. | Ordered and limited in SQL. |

Tie-breakers:

- A date column with 12 or fewer periods and one measure can be vertical bars; more periods, use a line.
- Two periods only (this year against last): use paired bars or a table with a change column, not a line.
- More than 4 categories on a time series: keep the top 4 and Other, or draw small multiples (one small chart per category, same axes).
- Two measures with different units never share one axis. Draw two charts.
- If the user asked for a pie or a gauge, deliver the bar or KPI equivalent and say why in one line: lengths compare more accurately than angles.

## Order on the page

1. The headline: the page title states the main finding; a one- or two-sentence summary under it gives the number that backs it.
2. Up to four KPI tiles. More than four and none of them is a headline.
3. The chart that carries the main finding, full width.
4. Supporting charts, two per row.
5. A table for readers who want exact values.
6. The data footer: per dataset, the fetch time, row count, and the SQL.

## Text on every chart

- **Title**: the finding, as a sentence without a full stop. "Churn doubled after the March price change", not "Churn by month".
- **Subtitle**: the measure, its unit, the grain and the time range. "Net revenue, USD per month, January 2025 to October 2026". Take the range from the profile's minimum and maximum, not from the question.
- **Note** (optional): a definition or caveat the reader needs ("Excludes refunds", "Top 10 of 3,214 customers").
- Axis titles only where the subtitle does not already say it: scatter plots and histograms need them, a monthly line does not.

## Colour

The templates ship one categorical palette, used in the same order everywhere:

| Slot | Hex | Use |
| - | - | - |
| 1 | `#0072B2` blue | The single series, or the first |
| 2 | `#D55E00` vermilion | Second |
| 3 | `#009E73` green | Third |
| 4 | `#C2639A` pink | Fourth |
| Other | `#6F7C87` grey | A series named `Other`, and any series beyond the fourth |

These were chosen so each has at least 3:1 contrast against both the light and the dark card background of the templates, and so the four stay apart under simulated red-green and blue-yellow colour blindness. The grey is close to the pink for some viewers, which is one reason it is reserved for the labelled Other series. The limits that follow:

- At most four coloured series on one chart. A fifth means top-4-plus-Other or small multiples.
- One measure, one colour. Do not give each bar of a ranking its own colour; colour would then encode nothing.
- Colour is never the only carrier: lines are named at their ends, bars carry values, the same data is available as a table.
- Keep a category on the same colour across every chart on the page. The templates assign colours in order of first appearance, so order the SQL the same way in each dataset (`order by` the period, then the category).
- No red and green for bad and good. Show direction with a sign and an arrow in text.
- Text is drawn in the theme's text colours (measured at 6:1 or better on the template backgrounds), not in series colours.

## Labels, numbers and dates

- Prefer labels on the marks to a legend: series names at the line ends, values at the bar ends. A legend is the fallback for stacked bars and scatter groups.
- Abbreviate on axes (`$150K`), give full precision where the reader reads a value (tooltips, tables, bar labels, KPI tiles).
- Currency always carries its symbol or code, and the subtitle names the currency. Percentages say what they are a percentage of.
- A ratio stored as 0.031 is formatted as a percentage (3.1%); do not multiply it in SQL and then format it again.
- Dates: a short month and a four-digit year for months (`Mar 2026`), the day added for daily data, `Q1 2026` for quarters; never a bare `03/04/26`, which reads differently in different countries. Dates are read and shown in UTC so a day does not shift with the viewer's time zone; say so in a note if the audience cares about local days.
- Tables: right-align numbers, same decimals down a column, units in the header.

## Leave out

Gridlines on the category axis, chart borders, drop shadows, gradients, 3D, background images, dual axes, rotated axis labels (switch to horizontal bars instead), decorative icons, animation, and a legend that repeats what direct labels already say. Bar charts start at zero; a line chart may zoom in, and when it does the subtitle or a note should make the scale obvious.

## States the reader must be able to see

| State | What the page shows |
| - | - |
| No rows | "The query returned no rows" in the chart's place. Never an empty axis. |
| Truncated dataset | A warning on the chart and at the top of the page that the data is incomplete. |
| Filters leave nothing (apps) | "No rows match these filters", with the filters still visible. |
| Old data | Always: "Data as of" with the fetch time near the title. |
| Chart library unavailable (HTML dashboard, offline) | The data tables, opened, with a line saying why. |

## Review the rendered result

Open it and check, in both light and dark: the title is a finding; every chart has unit and time range; no label is cut off or overlapping; numbers are formatted; colours are consistent between charts; the "data as of" stamp and the data footer are present; an empty or truncated dataset shows its state. Then narrow the window to phone width and check again.
