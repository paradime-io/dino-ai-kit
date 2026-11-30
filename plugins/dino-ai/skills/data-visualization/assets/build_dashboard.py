#!/usr/bin/env python3
"""Build one self-contained HTML dashboard from dataset snapshots.

Reads a dashboard spec (JSON) and the dataset files that dataset.py wrote:

    PROJECT_DIR/queries/<name>.sql
    PROJECT_DIR/data/<name>.csv
    PROJECT_DIR/data/manifest.json

and writes a single HTML file with the data inlined. The page never contacts
Paradime or a warehouse; its only network request is the pinned chart library.

Usage:
    build_dashboard.py --spec dashboard.json [--dir PROJECT_DIR] [--out dashboard.html]
    build_dashboard.py --spec dashboard.json --check        # validate only

Standard library only. Exit codes: 0 built, 1 the spec or data has errors,
64 bad usage.
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import html
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# One third-party script, from one CDN, at one exact version, checked by the
# browser against this hash (Subresource Integrity) before it runs.
CHART_LIB_URL = "https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.js"
CHART_LIB_SRI = "sha384-dug+JxfBvklEQdJ4AYuBBAIScUz0bVN73xpy273gcAwHjb3qI0fXmuYNaNfdyYJG"

CHART_TYPES = {"line", "area", "bar", "hbar", "scatter", "table"}
NUMERIC_TYPES = {"integer", "number"}
KPI_AGGREGATES = {"sum", "avg", "min", "max", "first", "last", "count"}
NUMBER_FORMATS = {"number", "integer", "compact", "currency", "percent", "percent-whole"}
DATE_FORMATS = {"day", "month", "quarter", "year", "datetime"}
# Four colours plus grey for "Other" is what the palette can keep apart.
MAX_COLOURED_SERIES = 4
OTHER_NAMES = {"other", "others", "all other", "all others"}

TEMPLATE_NAME = "dashboard_template.html"
_PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")
_APP_SCRIPT = re.compile(r'<script id="dashboard-app">(.*?)</script>', re.DOTALL)


class BuildError(Exception):
    """The spec or the dataset files cannot produce a dashboard."""


def script_safe_json(value: Any) -> str:
    """Serialise for a <script type="application/json"> block.

    The HTML parser ends a script element at the first "</script" whatever is
    around it, so "<" must not appear at all. Writing <, > and & as JSON
    unicode escapes keeps the text valid JSON and makes it impossible for a
    value such as "</script><script>alert(1)</script>" to close the block.
    U+2028 and U+2029 are escaped because older JavaScript parsers treat them
    as line ends.
    """
    text = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return (
        text.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace(" ", "\\u2028")
        .replace(" ", "\\u2029")
    )


def coerce(raw: Optional[str], column_type: str) -> Tuple[Any, bool]:
    """Turn one CSV cell into a JSON value. Returns (value, coerced_ok)."""
    if raw is None:
        return None, True
    text = raw.strip()
    if text == "" or text.lower() in ("null", "none", "nan"):
        return None, True
    if column_type == "integer":
        try:
            return int(text), True
        except ValueError:
            pass
    if column_type in NUMERIC_TYPES:
        try:
            number = float(text)
        except ValueError:
            return None, False
        if math.isnan(number) or math.isinf(number):
            return None, False
        return (int(number) if column_type == "integer" and number.is_integer() else number), True
    if column_type == "boolean":
        lowered = text.lower()
        if lowered in ("true", "t", "1", "yes", "y"):
            return True, True
        if lowered in ("false", "f", "0", "no", "n"):
            return False, True
        return None, False
    return raw, True


def load_manifest(project_dir: Path) -> Dict[str, Any]:
    path = project_dir / "data" / "manifest.json"
    if not path.is_file():
        raise BuildError(
            f"{path} not found. Fetch the datasets first with dataset.py (fetch or save) using --dir {project_dir}."
        )
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise BuildError(f"{path} is not valid JSON: {error}") from error
    datasets = manifest.get("datasets") if isinstance(manifest, dict) else None
    if not isinstance(datasets, dict):
        raise BuildError(f'{path} has no "datasets" object.')
    return datasets


def load_dataset(project_dir: Path, name: str, entry: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    csv_path = project_dir / entry.get("csv_file", f"data/{name}.csv")
    sql_path = project_dir / entry.get("sql_file", f"queries/{name}.sql")
    if not csv_path.is_file():
        raise BuildError(f"Dataset '{name}': {csv_path} not found.")
    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader, [])
        raw_rows = [row for row in reader if row]

    declared = {c.get("name"): c.get("type", "string") for c in entry.get("columns") or [] if isinstance(c, dict)}
    columns = [{"name": column, "type": declared.get(column, "string")} for column in header]
    missing_types = [column for column in header if column not in declared]
    if missing_types:
        warnings.append(f"Dataset '{name}': no type in the manifest for {', '.join(missing_types)}; treated as text.")

    rows: List[List[Any]] = []
    bad_cells = 0
    for raw in raw_rows:
        row = []
        for index, column in enumerate(columns):
            value, ok = coerce(raw[index] if index < len(raw) else None, column["type"])
            bad_cells += 0 if ok else 1
            row.append(value)
        rows.append(row)
    if bad_cells:
        warnings.append(f"Dataset '{name}': {bad_cells} cell(s) did not match their column type and are shown as blank.")

    row_limit = entry.get("row_limit")
    truncated = bool(entry.get("truncated")) or (isinstance(row_limit, int) and row_limit > 0 and len(rows) >= row_limit)
    if truncated:
        warnings.append(
            f"Dataset '{name}' is truncated ({len(rows)} rows at a row limit of {row_limit}). "
            "Aggregate further in the SQL and fetch again; the page will carry an 'Incomplete data' banner until then."
        )
    if not rows:
        warnings.append(f"Dataset '{name}' has no rows. Its charts will show an empty state.")

    return {
        "columns": columns,
        "rows": rows,
        "sql": sql_path.read_text(encoding="utf-8").strip() if sql_path.is_file() else "",
        "fetched_at": entry.get("fetched_at"),
        "row_limit": row_limit,
        "truncated": truncated,
        "backend": entry.get("backend"),
    }


def _check_format(value: Any, where: str, errors: List[str], allow_dates: bool) -> None:
    if value is None:
        return
    kind = str(value).split(":")[0]
    allowed = NUMBER_FORMATS | (DATE_FORMATS if allow_dates else set())
    if kind not in allowed:
        errors.append(f"{where}: unknown format '{value}'. Use one of {', '.join(sorted(allowed))}.")


def validate(spec: Dict[str, Any], datasets: Dict[str, Dict[str, Any]], warnings: List[str]) -> List[str]:
    errors: List[str] = []

    def column_type(dataset: str, column: str) -> Optional[str]:
        for item in datasets[dataset]["columns"]:
            if item["name"] == column:
                return item["type"]
        return None

    def need_column(where: str, dataset: str, column: Any, numeric: bool = False) -> None:
        if not isinstance(column, str) or not column:
            errors.append(f"{where}: a column name is required.")
            return
        found = column_type(dataset, column)
        if found is None:
            available = ", ".join(c["name"] for c in datasets[dataset]["columns"])
            errors.append(f"{where}: column '{column}' is not in dataset '{dataset}' (columns: {available}).")
        elif numeric and found not in NUMERIC_TYPES and datasets[dataset]["rows"]:
            # An empty result has no values to infer types from, so its columns
            # are all text; the chart will show the empty state instead.
            errors.append(f"{where}: column '{column}' has type {found}; a number is needed here.")

    if not str(spec.get("title") or "").strip():
        errors.append("title: required. State the main finding, for example 'Revenue grew 18% in 2026, led by EMEA'.")
    charts = spec.get("charts") or []
    kpis = spec.get("kpis") or []
    if not charts and not kpis:
        errors.append("Add at least one entry to charts or kpis.")

    for index, kpi in enumerate(kpis):
        where = f"kpis[{index}]"
        dataset = kpi.get("dataset")
        if dataset not in datasets:
            errors.append(f"{where}: dataset '{dataset}' is not in data/manifest.json.")
            continue
        if not str(kpi.get("label") or "").strip():
            errors.append(f"{where}: label is required and should name the measure, its unit and its period.")
        aggregate = kpi.get("agg", "sum")
        if aggregate not in KPI_AGGREGATES:
            errors.append(f"{where}: agg must be one of {', '.join(sorted(KPI_AGGREGATES))}.")
        need_column(where, dataset, kpi.get("column"), numeric=aggregate != "count")
        if isinstance(kpi.get("compare"), dict):
            need_column(f"{where}.compare", dataset, kpi["compare"].get("column"), numeric=True)
        _check_format(kpi.get("format"), where, errors, allow_dates=False)

    for index, chart in enumerate(charts):
        where = f"charts[{index}]"
        kind = chart.get("type")
        if kind in ("pie", "donut", "doughnut"):
            errors.append(f"{where}: pie charts are not supported. For shares use hbar sorted by value, or bar with normalize.")
            continue
        if kind not in CHART_TYPES:
            errors.append(f"{where}: type must be one of {', '.join(sorted(CHART_TYPES))}.")
            continue
        dataset = chart.get("dataset")
        if dataset not in datasets:
            errors.append(f"{where}: dataset '{dataset}' is not in data/manifest.json.")
            continue
        if not str(chart.get("title") or "").strip():
            errors.append(f"{where}: title is required and should state what the chart shows as a finding.")
        if not str(chart.get("subtitle") or "").strip():
            errors.append(f"{where}: subtitle is required. Give the unit and the time range, for example 'USD, monthly, Jan 2025 to Oct 2026'.")
        formats = chart.get("format") or {}
        if not isinstance(formats, dict):
            errors.append(f"{where}: format must be an object such as {{\"y\": \"currency:USD\"}}.")
            formats = {}

        if kind == "table":
            for column in chart.get("columns") or []:
                name = column.get("column") if isinstance(column, dict) else column
                need_column(where, dataset, name)
                if isinstance(column, dict):
                    _check_format(column.get("format"), where, errors, allow_dates=True)
            continue

        measures = chart.get("y") if isinstance(chart.get("y"), list) else [chart.get("y")]
        need_column(f"{where}.x", dataset, chart.get("x"), numeric=kind == "scatter")
        for measure in measures:
            need_column(f"{where}.y", dataset, measure, numeric=True)
        _check_format(formats.get("y"), f"{where}.format.y", errors, allow_dates=False)
        _check_format(formats.get("x"), f"{where}.format.x", errors, allow_dates=kind != "scatter")
        if chart.get("series"):
            need_column(f"{where}.series", dataset, chart["series"])
            if len(measures) > 1:
                errors.append(f"{where}: use either a series column or several y columns, not both.")
        if kind == "scatter" and chart.get("label"):
            need_column(f"{where}.label", dataset, chart["label"])
        if errors:
            continue

        data = datasets[dataset]
        names = [c["name"] for c in data["columns"]]
        if chart.get("series"):
            position = names.index(chart["series"])
            distinct = {str(row[position]) for row in data["rows"]}
            coloured = {name for name in distinct if name.lower() not in OTHER_NAMES}
            if len(coloured) > MAX_COLOURED_SERIES:
                warnings.append(
                    f"{where}: series '{chart['series']}' has {len(coloured)} values. Only {MAX_COLOURED_SERIES} get their "
                    "own colour; the rest are drawn grey. Keep the top few in SQL and group the rest as 'Other'."
                )
        elif len(measures) > MAX_COLOURED_SERIES:
            warnings.append(f"{where}: {len(measures)} measures on one chart. Only {MAX_COLOURED_SERIES} get their own colour.")
        if kind in ("line", "area") and data["rows"] and column_type(dataset, chart["x"]) not in ("date", "datetime", "integer", "number"):
            warnings.append(f"{where}: a {kind} chart implies order along x, but '{chart['x']}' is text. Use bar or hbar for categories.")
        if kind in ("bar", "hbar") and not chart.get("series") and len(measures) == 1:
            position = names.index(chart["x"])
            bars = len({str(row[position]) for row in data["rows"]})
            if kind == "hbar" and bars > 20:
                warnings.append(f"{where}: {bars} bars. Rank in SQL and keep the top 10 to 15.")
    return errors


def build(spec: Dict[str, Any], project_dir: Path, template: str) -> Tuple[str, List[str]]:
    """Return (html, warnings). Raises BuildError when the spec cannot be built."""
    warnings: List[str] = []
    if not isinstance(spec, dict):
        raise BuildError("The spec must be a JSON object.")
    manifest = load_manifest(project_dir)

    wanted: List[str] = []
    for item in list(spec.get("kpis") or []) + list(spec.get("charts") or []):
        if not isinstance(item, dict):
            raise BuildError("Every entry in kpis and charts must be an object.")
        name = item.get("dataset")
        if isinstance(name, str) and name not in wanted:
            wanted.append(name)
    unknown = [name for name in wanted if name not in manifest]
    if unknown:
        raise BuildError(
            f"Not in data/manifest.json: {', '.join(unknown)}. Known datasets: {', '.join(sorted(manifest)) or 'none'}."
        )
    datasets = {name: load_dataset(project_dir, name, manifest[name], warnings) for name in wanted}

    errors = validate(spec, datasets, warnings)
    if errors:
        raise BuildError("\n".join(errors))

    match = _APP_SCRIPT.search(template)
    if not match:
        raise BuildError('The template has no <script id="dashboard-app"> block.')
    # The policy lets exactly two scripts run: the pinned library and the inline
    # program whose hash is computed here. Anything else that reached the page
    # would be refused by the browser, and connect-src is closed, so the page
    # cannot send the data anywhere.
    script_hash = base64.b64encode(hashlib.sha256(match.group(1).encode("utf-8")).digest()).decode("ascii")
    policy = (
        "default-src 'none'; "
        f"script-src 'sha256-{script_hash}' {CHART_LIB_URL}; "
        "style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'"
    )
    payload = {
        "spec": spec,
        "datasets": datasets,
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    values = {
        "LANG": html.escape(str(spec.get("locale") or "en"), quote=True),
        "TITLE": html.escape(str(spec["title"]), quote=True),
        "CSP": html.escape(policy, quote=True),
        "CHART_LIB_URL": html.escape(CHART_LIB_URL, quote=True),
        "CHART_LIB_SRI": html.escape(CHART_LIB_SRI, quote=True),
        "PAYLOAD_JSON": script_safe_json(payload),
    }

    def fill(found: "re.Match[str]") -> str:
        key = found.group(1)
        if key not in values:
            raise BuildError(f"The template has an unknown placeholder {{{{{key}}}}}.")
        return values[key]

    # One pass over the template, so text inside the data can never be read as a placeholder.
    return _PLACEHOLDER.sub(fill, template), warnings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build a self-contained HTML dashboard from dataset snapshots.")
    parser.add_argument("--spec", required=True, help="Dashboard spec (JSON file).")
    parser.add_argument("--dir", default=".", help="Project folder holding queries/ and data/ (default: current folder).")
    parser.add_argument("--out", help="Output HTML file (default: dashboard.html in the project folder).")
    parser.add_argument("--template", help=f"HTML template (default: {TEMPLATE_NAME} next to this script).")
    parser.add_argument("--check", action="store_true", help="Validate the spec and data without writing the file.")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    project_dir = Path(args.dir)
    template_path = Path(args.template) if args.template else Path(__file__).resolve().parent / TEMPLATE_NAME
    try:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        template = template_path.read_text(encoding="utf-8")
    except (OSError, ValueError) as error:
        print(f"Usage error: {error}", file=sys.stderr)
        return 64
    try:
        page, warnings = build(spec, project_dir, template)
    except BuildError as error:
        print(f"Cannot build the dashboard:\n{error}", file=sys.stderr)
        return 1
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    if args.check:
        print(json.dumps({"ok": True, "warnings": warnings}, indent=2))
        return 0
    out_path = Path(args.out) if args.out else project_dir / "dashboard.html"
    out_path.write_text(page, encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(out_path), "bytes": len(page.encode("utf-8")), "warnings": warnings}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
