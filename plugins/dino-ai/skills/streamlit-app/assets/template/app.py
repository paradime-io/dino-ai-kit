"""Streamlit app over dataset snapshots fetched through Paradime.

The app reads data/manifest.json and the CSV files it lists. It holds no
Paradime API key and no warehouse credential, and it never runs a query: it
shows the data as of the fetch time in the manifest. To refresh, re-run the
saved queries in queries/ through Paradime (see README.md), then reload.

Run:  streamlit run app.py
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
MANIFEST_PATH = ROOT / "data" / "manifest.json"

# ---------------------------------------------------------------------------
# What the app shows. Edit this block; the code below reads it.
#
# With "dataset": None the app lays itself out from the first dataset in the
# manifest, which is enough to check that the data loads. Replace it with the
# real layout before handing the app over: titles that state findings, the
# unit and time range in every subtitle, a format on every measure.
# ---------------------------------------------------------------------------
APP: Dict[str, Any] = {
    "title": "Replace with the main finding",
    "summary": "",
    # The dataset the sidebar filters are built from.
    "dataset": None,
    # A date or datetime column for the period filter, or None.
    "date_column": None,
    # Text columns offered as multi-select filters. A filter applies to every
    # dataset that has a column of that name.
    "filters": [],
    # Up to four headline numbers. Each: label, column, agg (sum, avg, min,
    # max, count, last), format. For a ratio use numerator and denominator
    # instead of column, so it is recomputed correctly under filters.
    # Optional: dataset (defaults to the main one).
    "kpis": [],
    # Charts in page order; the first is drawn full width. Each: type (line,
    # bar, hbar, scatter), title, subtitle, x, y, optional series, format,
    # dataset, top (hbar: how many bars), stack ("normalize" for 100% bars).
    "charts": [],
    # The table under the charts: {"dataset": ..., "columns": [...],
    # "formats": {column: format}} or None for no table.
    "table": {},
}

# One categorical palette for both themes: every colour has at least 3:1
# contrast on Streamlit's light and dark backgrounds. Four colours is the
# limit; a series named "Other" and any series past the fourth are grey.
PALETTE = ["#0072B2", "#D55E00", "#009E73", "#C2639A"]
OTHER_COLOUR = "#6F7C87"
OTHER_NAMES = {"other", "others", "all other", "all others"}

NUMERIC_TYPES = {"integer", "number"}
CURRENCY_SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥", "INR": "₹"}


# ------------------------------- loading -----------------------------------

def load_manifest() -> Dict[str, Dict[str, Any]]:
    if not MANIFEST_PATH.is_file():
        return {}
    try:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except ValueError:
        return {}
    datasets = manifest.get("datasets") if isinstance(manifest, dict) else None
    return datasets if isinstance(datasets, dict) else {}


@st.cache_data(show_spinner=False)
def read_dataset(csv_path: str, modified: float, columns_json: str) -> pd.DataFrame:
    """Read one CSV and apply the column types recorded in the manifest.

    `modified` is the file's modification time: replacing the file changes the
    cache key, so a refreshed dataset is picked up on the next rerun.
    """
    frame = pd.read_csv(csv_path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    for column in json.loads(columns_json):
        name, kind = column.get("name"), column.get("type", "string")
        if name not in frame.columns:
            continue
        values = frame[name].str.strip().replace({"": None, "null": None, "NULL": None})
        if kind == "integer":
            frame[name] = pd.to_numeric(values, errors="coerce").astype("Int64")
        elif kind == "number":
            frame[name] = pd.to_numeric(values, errors="coerce").astype("float64")
        elif kind in ("date", "datetime"):
            parsed = pd.to_datetime(values, errors="coerce", utc=True)
            frame[name] = parsed.dt.tz_localize(None)
        elif kind == "boolean":
            frame[name] = values.str.lower().map(
                {"true": True, "t": True, "1": True, "yes": True, "false": False, "f": False, "0": False, "no": False}
            )
        else:
            frame[name] = values
    return frame


def load_frame(name: str, entry: Dict[str, Any]) -> pd.DataFrame:
    path = ROOT / entry.get("csv_file", f"data/{name}.csv")
    if not path.is_file():
        return pd.DataFrame()
    return read_dataset(str(path), path.stat().st_mtime, json.dumps(entry.get("columns") or []))


def read_sql(name: str, entry: Dict[str, Any]) -> str:
    path = ROOT / entry.get("sql_file", f"queries/{name}.sql")
    return path.read_text(encoding="utf-8").strip() if path.is_file() else "SQL not recorded."


def is_truncated(entry: Dict[str, Any]) -> bool:
    limit, rows = entry.get("row_limit"), entry.get("rows")
    return bool(entry.get("truncated")) or (isinstance(limit, int) and isinstance(rows, int) and 0 < limit <= rows)


def column_types(entry: Dict[str, Any]) -> Dict[str, str]:
    return {c.get("name"): c.get("type", "string") for c in entry.get("columns") or []}


# ------------------------------ formatting ---------------------------------

_MARKDOWN_SPECIALS = set("\\`*_{}[]<>()#+-.!|~$:")


def plain(text: Any) -> str:
    """Escape text for Streamlit's Markdown widgets (title, subheader, caption, metric label).

    Without this, "$60 and $100" is typeset as a formula and "*" starts
    emphasis. Every title and label goes through here, so nothing in APP or in
    the data is read as Markdown.
    """
    return "".join("\\" + ch if ch in _MARKDOWN_SPECIALS else ch for ch in str(text))


def text_colour() -> str:
    """The colour for labels drawn inside charts, matched to the active theme."""
    try:
        return "#E8EDF2" if st.context.theme.type == "dark" else "#16202A"
    except Exception:  # an older Streamlit without theme detection
        return OTHER_COLOUR

def format_number(value: Any, fmt: Optional[str] = None) -> str:
    """Format one number. fmt: number, number:N, integer, compact, currency:CODE, percent, percent-whole."""
    if value is None or pd.isna(value):
        return "–"
    kind, _, arg = (fmt or "number").partition(":")
    number = float(value)
    if kind == "percent":
        return f"{number * 100:.1f}%"
    if kind == "percent-whole":
        return f"{number:.1f}%"
    if kind == "compact":
        return compact(number)
    if kind == "currency":
        symbol = CURRENCY_SYMBOLS.get(arg or "USD", f"{arg} ")
        sign = "−" if number < 0 else ""
        return f"{sign}{symbol}{abs(number):,.0f}"
    if kind == "integer":
        return f"{number:,.0f}"
    if arg:
        return f"{number:,.{int(arg)}f}"
    return f"{number:,.2f}".rstrip("0").rstrip(".") if number % 1 else f"{number:,.0f}"


def compact(number: float) -> str:
    for threshold, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(number) >= threshold:
            return f"{number / threshold:.1f}".rstrip("0").rstrip(".") + suffix
    return f"{number:,.0f}" if number == int(number) else f"{number:,.1f}"


def d3_format(fmt: Optional[str], axis: bool) -> str:
    """The same formats as a d3-format string, for chart axes and tooltips."""
    kind, _, arg = (fmt or "number").partition(":")
    if kind == "percent":
        return ".0%" if axis else ".1%"
    if kind == "currency":
        symbol = CURRENCY_SYMBOLS.get(arg or "USD", "")
        return f"{symbol}~s" if axis else f"{symbol},.0f"
    if kind == "integer":
        return "~s" if axis else ",.0f"
    return "~s" if axis else ",.2~f"


def is_monthly(values: pd.Series) -> bool:
    dates = values.dropna()
    return len(dates) > 0 and bool((dates.dt.day == 1).all()) and bool((dates.dt.hour == 0).all())


def format_period(value: Any, monthly: bool) -> str:
    return pd.Timestamp(value).strftime("%b %Y" if monthly else "%d %b %Y")


def format_fetched(value: Optional[str]) -> str:
    if not value:
        return "an unrecorded time"
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    return value if pd.isna(parsed) else parsed.strftime("%d %b %Y, %H:%M UTC")


# -------------------------------- layout -----------------------------------

def auto_layout(manifest: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """A starting layout derived from the first dataset's column types."""
    name = next(iter(manifest))
    entry = manifest[name]
    types = column_types(entry)
    frame = load_frame(name, entry)
    dates = [c for c, t in types.items() if t in ("date", "datetime")]
    measures = [c for c, t in types.items() if t in NUMERIC_TYPES]
    categories = [c for c, t in types.items() if t == "string" and c in frame and 1 < frame[c].nunique() <= 30]
    charts: List[Dict[str, Any]] = []
    if measures and dates:
        series = next((c for c in categories if frame[c].nunique() <= 5), None)
        charts.append({"type": "line", "title": f"{measures[0]} over time", "subtitle": f"Sum of {measures[0]} by {dates[0]}",
                       "x": dates[0], "y": measures[0], "series": series})
    if measures and categories:
        charts.append({"type": "hbar", "title": f"{measures[0]} by {categories[0]}", "subtitle": f"Sum of {measures[0]}",
                       "x": categories[0], "y": measures[0]})
    return {
        "title": f"Dataset: {name}",
        "summary": "Automatic layout. Edit APP at the top of app.py to say what this data shows.",
        "dataset": name,
        "date_column": dates[0] if dates else None,
        "filters": categories[:3],
        "kpis": [{"label": f"Total {m}", "column": m, "agg": "sum"} for m in measures[:3]],
        "charts": charts,
        "table": {},
    }


def sidebar_filters(app: Dict[str, Any], frame: pd.DataFrame) -> Dict[str, Any]:
    """Draw the filters and return the selection: {"period": (start, end) or None, "values": {column: [..]}}."""
    selection: Dict[str, Any] = {"period": None, "values": {}}
    st.sidebar.header("Filters")
    date_column = app.get("date_column")
    if date_column and date_column in frame and frame[date_column].notna().any():
        periods = sorted(frame[date_column].dropna().unique())
        monthly = is_monthly(frame[date_column])
        if len(periods) > 1:
            start, end = st.sidebar.select_slider(
                "Period",
                options=periods,
                value=(periods[0], periods[-1]),
                format_func=lambda value: format_period(value, monthly),
            )
            selection["period"] = (date_column, start, end)
    for column in app.get("filters") or []:
        if column not in frame:
            continue
        options = sorted(str(v) for v in frame[column].dropna().unique())
        chosen = st.sidebar.multiselect(plain(column.replace("_", " ").capitalize()), options, placeholder="All")
        if chosen:
            selection["values"][column] = chosen
    if st.sidebar.button("Reload data files", help="Re-read the files in data/. This does not query the warehouse."):
        st.cache_data.clear()
        st.rerun()
    return selection


def apply_filters(frame: pd.DataFrame, selection: Dict[str, Any]) -> pd.DataFrame:
    """Apply each filter to a dataset when the dataset has that column."""
    result = frame
    if selection["period"]:
        column, start, end = selection["period"]
        if column in result:
            result = result[(result[column] >= start) & (result[column] <= end)]
    for column, chosen in selection["values"].items():
        if column in result:
            result = result[result[column].astype(str).isin(chosen)]
    return result


def kpi_value(frame: pd.DataFrame, kpi: Dict[str, Any]) -> Optional[float]:
    if frame.empty:
        return None
    if kpi.get("numerator") and kpi.get("denominator"):
        # A ratio is recomputed from its parts, never averaged across rows.
        denominator = frame[kpi["denominator"]].sum()
        return float(frame[kpi["numerator"]].sum() / denominator) if denominator else None
    values = frame[kpi["column"]].dropna()
    how = kpi.get("agg", "sum")
    if how == "count":
        return float(len(frame))
    if values.empty:
        return None
    if how == "last":
        return float(values.iloc[-1])
    return float({"sum": values.sum, "avg": values.mean, "min": values.min, "max": values.max}[how]())


def colour_scale(names: List[str]) -> alt.Scale:
    colours, used = [], 0
    for name in names:
        if str(name).lower() in OTHER_NAMES or used >= len(PALETTE):
            colours.append(OTHER_COLOUR)
        else:
            colours.append(PALETTE[used])
            used += 1
    return alt.Scale(domain=names, range=colours)


def build_chart(spec: Dict[str, Any], frame: pd.DataFrame, types: Dict[str, str], all_names: List[str]) -> alt.Chart:
    """Draw one chart from the filtered rows.

    `all_names` are the series values of the unfiltered dataset, in order of
    first appearance. Colours come from that list, so a series keeps its
    colour when a filter removes the others.
    """
    kind, x, y, series = spec["type"], spec["x"], spec["y"], spec.get("series")
    fmt = spec.get("format")
    tooltip_format, axis_format = d3_format(fmt, axis=False), d3_format(fmt, axis=True)
    x_title, y_title = spec.get("x_label"), spec.get("y_label")

    if kind == "scatter":
        fields = [c for c in (spec.get("label"), series, x, y) if c]
        encoding: Dict[str, Any] = {
            "x": alt.X(f"{x}:Q", title=x_title or x, axis=alt.Axis(format=d3_format(spec.get("x_format"), True))),
            "y": alt.Y(f"{y}:Q", title=y_title or y, axis=alt.Axis(format=axis_format)),
            "tooltip": fields,
        }
        if series:
            encoding["color"] = alt.Color(f"{series}:N", scale=colour_scale(all_names), legend=alt.Legend(title=None, orient="top"))
        return alt.Chart(frame[fields].dropna(subset=[x, y])).mark_circle(size=60, opacity=0.7, color=PALETTE[0]).encode(**encoding)

    # Sum the measure to the grain the chart draws. Only additive measures
    # survive this; see README.md for ratios and distinct counts.
    keys = [x] + ([series] if series else [])
    data = frame.groupby(keys, as_index=False, dropna=False, sort=False)[y].sum()
    names = list(dict.fromkeys(data[series].astype(str))) if series else []
    colour = (
        alt.Color(f"{series}:N", scale=colour_scale(all_names), legend=None if kind == "line" else alt.Legend(title=None, orient="top"))
        if series else alt.value(PALETTE[0])
    )
    temporal = types.get(x) in ("date", "datetime")
    monthly = temporal and is_monthly(data[x])
    time_axis = alt.Axis(grid=False, labelAngle=0, labelOverlap=True, format="%b %Y" if monthly else "%d %b %Y")
    tooltip = [alt.Tooltip(f"{x}:{'T' if temporal else 'N'}", title=x_title or x)]
    if series:
        tooltip.append(alt.Tooltip(f"{series}:N"))
    tooltip.append(alt.Tooltip(f"{y}:Q", format=tooltip_format, title=y_title or y))

    if kind == "line":
        x_encoding = (
            alt.X(f"{x}:T", title=x_title, axis=time_axis)
            if temporal else alt.X(f"{x}:O", title=x_title, axis=alt.Axis(grid=False, labelAngle=0))
        )
        y_encoding = alt.Y(f"{y}:Q", title=y_title, axis=alt.Axis(format=axis_format, tickCount=5))
        base = alt.Chart(data)
        lines = base.mark_line(strokeWidth=2, point=len(data[x].unique()) <= 24).encode(x=x_encoding, y=y_encoding, color=colour, tooltip=tooltip)
        if not series:
            return lines
        # Name each line at its right-hand end instead of using a legend.
        ends = data[data[x] == data[x].max()]
        labels = alt.Chart(ends).mark_text(align="left", dx=8, fontSize=12, color=text_colour()).encode(
            x=x_encoding, y=alt.Y(f"{y}:Q"), text=f"{series}:N"
        )
        widest = max((len(str(name)) for name in names), default=0)
        return (lines + labels).properties(padding={"left": 5, "top": 8, "bottom": 5, "right": 16 + widest * 7})

    if kind == "hbar":
        if not series:
            data = data.sort_values(y, ascending=False).head(int(spec.get("top", 15)))
        order = list(dict.fromkeys(data.sort_values(y, ascending=False)[x].astype(str)))
        data = data.assign(**{x: data[x].astype(str)})
        bars = alt.Chart(data).mark_bar(cornerRadiusEnd=2).encode(
            y=alt.Y(f"{x}:N", sort=order, title=x_title, axis=alt.Axis(labelLimit=220)),
            x=alt.X(f"{y}:Q", title=y_title, axis=None if not series else alt.Axis(format=axis_format, tickCount=5)),
            color=colour,
            tooltip=tooltip,
        )
        if series:
            return bars
        # One series: put the value on each bar, which makes the axis redundant.
        labels = alt.Chart(data.assign(_label=data[y].map(lambda value: format_number(value, fmt)))).mark_text(
            align="left", dx=5, fontSize=12, color=text_colour()
        ).encode(y=alt.Y(f"{x}:N", sort=order), x=alt.X(f"{y}:Q"), text="_label:N")
        return (bars + labels).properties(height=max(120, 30 * len(order) + 20), padding={"left": 5, "top": 5, "bottom": 5, "right": 70})

    stack = spec.get("stack")
    y_axis_format = ".0%" if stack == "normalize" else axis_format
    return alt.Chart(data).mark_bar().encode(
        # Bars over dates use one band per period, labelled like the line charts.
        x=(
            alt.X(f"{'yearmonth' if monthly else 'yearmonthdate'}({x}):O", title=x_title, axis=time_axis)
            if temporal else alt.X(f"{x}:O", title=x_title, axis=alt.Axis(grid=False, labelAngle=0))
        ),
        y=alt.Y(f"{y}:Q", title=y_title, stack=stack if stack else (True if series else None), axis=alt.Axis(format=y_axis_format, tickCount=5)),
        color=colour,
        tooltip=tooltip,
    )


def render_chart(spec: Dict[str, Any], frame: pd.DataFrame, entry: Dict[str, Any], unfiltered: pd.DataFrame) -> None:
    st.subheader(plain(spec["title"]))
    st.caption(plain(spec.get("subtitle", "")))
    if is_truncated(entry):
        st.warning(f"Incomplete: the query hit the {entry.get('row_limit')}-row limit, so some rows are missing.")
    missing = [c for c in (spec.get("x"), spec.get("y"), spec.get("series")) if c and c not in frame]
    if missing:
        st.error(plain(f"Column not in the dataset: {', '.join(missing)}. Check APP in app.py against data/manifest.json."))
        return
    if frame.empty:
        st.info("No rows match these filters.")
        return
    series = spec.get("series")
    all_names = list(dict.fromkeys(unfiltered[series].astype(str))) if series else []
    st.altair_chart(build_chart(spec, frame, column_types(entry), all_names), width="stretch")


def render_table(app: Dict[str, Any], frames: Dict[str, pd.DataFrame], manifest: Dict[str, Dict[str, Any]]) -> None:
    table = app.get("table")
    if table is None:
        return
    name = table.get("dataset") or app["dataset"]
    frame = frames[name]
    columns = [c for c in (table.get("columns") or list(frame.columns)) if c in frame]
    st.subheader(plain(table.get("title") or "Rows"))
    if frame.empty:
        st.info("No rows match these filters.")
        return
    formats = table.get("formats") or {}
    types = column_types(manifest[name])
    view = frame[columns]
    formatters: Dict[str, Any] = {}
    for column in columns:
        kind = types.get(column)
        if kind in NUMERIC_TYPES:
            formatters[column] = lambda value, f=formats.get(column) or kind: format_number(value, f)
        elif kind == "date":
            formatters[column] = lambda value, monthly=is_monthly(view[column]): "–" if pd.isna(value) else format_period(value, monthly)
    # A Styler changes how cells are shown, not their values, so sorting by a column still sorts numbers as numbers.
    st.dataframe(view.style.format(formatters, na_rep="–"), width="stretch", hide_index=True)
    st.caption(plain(f"{len(view):,} rows after filters."))


def render_data_footer(manifest: Dict[str, Dict[str, Any]], used: List[str]) -> None:
    st.divider()
    st.subheader("Data")
    st.caption(
        "This app reads saved query results. It does not connect to the warehouse. "
        "To update it, re-run the queries below through Paradime (see README.md) and reload."
    )
    for name in used:
        entry = manifest[name]
        facts = [
            f"{entry.get('rows', '?')} rows",
            f"fetched {format_fetched(entry.get('fetched_at'))}",
            f"through Paradime ({entry.get('backend')})" if entry.get("backend") else "through Paradime",
            f"row limit {entry.get('row_limit')}" if entry.get("row_limit") else "",
            "TRUNCATED at the row limit" if is_truncated(entry) else "",
        ]
        with st.expander(plain(name)):
            # st.text and st.code show their argument as plain text, never as Markdown or HTML.
            st.text(" · ".join(fact for fact in facts if fact))
            st.code(read_sql(name, entry), language="sql")


def main() -> None:
    manifest = load_manifest()
    configured = bool(APP.get("dataset"))
    st.set_page_config(page_title=APP["title"] if configured else "Data app", layout="wide")

    if not manifest:
        st.title("No data yet")
        st.info(
            "data/manifest.json was not found or lists no datasets. Fetch the datasets through Paradime "
            "(see README.md, 'Refresh the data'), then reload this page."
        )
        st.stop()

    app = APP if configured else auto_layout(manifest)
    used: List[str] = []
    for item in [app] + list(app.get("kpis") or []) + list(app.get("charts") or []) + [app.get("table") or {}]:
        name = item.get("dataset") or app["dataset"]
        if name not in used:
            used.append(name)
    unknown = [name for name in used if name not in manifest]
    if unknown:
        st.error(plain(f"Not in data/manifest.json: {', '.join(unknown)}. Known datasets: {', '.join(manifest)}."))
        st.stop()

    raw = {name: load_frame(name, manifest[name]) for name in used}
    selection = sidebar_filters(app, raw[app["dataset"]])
    frames = {name: apply_filters(frame, selection) for name, frame in raw.items()}

    st.title(plain(app["title"]))
    if app.get("summary"):
        st.write(plain(app["summary"]))
    fetched = sorted(manifest[name].get("fetched_at") or "" for name in used)
    st.caption(plain(f"Data as of {format_fetched(fetched[0])}. Snapshot fetched through Paradime; not live."))
    truncated = [name for name in used if is_truncated(manifest[name])]
    if truncated:
        st.warning(
            plain(f"Incomplete data: {', '.join(truncated)} reached the row limit, so totals and rankings built on "
                  "it may be wrong. Aggregate further in the SQL and fetch again.")
        )

    kpis = list(app.get("kpis") or [])[:4]
    if kpis:
        for column, kpi in zip(st.columns(len(kpis)), kpis):
            frame = frames[kpi.get("dataset") or app["dataset"]]
            value = kpi_value(frame, kpi)
            column.metric(plain(kpi["label"]), "No data" if value is None else format_number(value, kpi.get("format")))

    charts = list(app.get("charts") or [])
    if charts:
        first = charts[0]
        name = first.get("dataset") or app["dataset"]
        render_chart(first, frames[name], manifest[name], raw[name])
        for start in range(1, len(charts), 2):
            for column, spec in zip(st.columns(2), charts[start:start + 2]):
                with column:
                    name = spec.get("dataset") or app["dataset"]
                    render_chart(spec, frames[name], manifest[name], raw[name])

    render_table(app, frames, manifest)
    render_data_footer(manifest, used)


main()
