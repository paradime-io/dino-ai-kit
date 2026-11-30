#!/usr/bin/env python3
"""Keep SQL query results as dataset snapshots that charts and apps are built on.

A dataset is three things in a project directory:

    queries/<name>.sql     the statement, after the SQL guard
    data/<name>.csv        its result
    data/manifest.json     rows, column types, when it was fetched, whether it was cut off

Dashboards, Streamlit apps and React apps made by the kit read these files.
They hold no credentials and never query the warehouse themselves, so
"refresh" always means running the saved queries through Paradime again.

Usage:
    dataset.py [--dir DIR] fetch   --name NAME (--sql "..." | --sql-file F) [--limit N] [--dialect D] [--agent NAME]
    dataset.py [--dir DIR] save    --name NAME (--sql "..." | --sql-file F) --csv-file FILE|-
    dataset.py [--dir DIR] profile --name NAME
    dataset.py [--dir DIR] list

`fetch` checks the statement with sql_guard, has a DinoAI agent run it in the
workspace and relay the result as CSV, then stores it. The rows pass through
the agent's reply, so for exact figures prefer the Paradime MCP
`run_sql_query` tool and store its CSV with `save`.

Exit codes: 0 ok, 1 blocked by the SQL guard, 5 the query or agent run
failed, 6 timed out, 7 the agent's reply held no usable CSV, 64 bad usage,
plus the credential and transport codes of paradime_api.py.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import dino_agent
import paradime_api
import sql_guard

EXIT_BLOCKED = 1
EXIT_NO_CSV = 7

NAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
ERROR_MARKER = "QUERY_ERROR:"
MANIFEST_VERSION = 1

AGENT_PROMPT = """Run this SQL query against the connected warehouse exactly as written, with the SQL execution tool. Do not change it and do not run any other statement.

```sql
{sql}
```

Reply with only the complete result as CSV inside one ```csv fenced block: a header row with the column names, then every row returned, with values quoted where they contain a comma, quote or line break. No commentary, no summary, no rounding, no omitted rows.
If the query fails, reply with one line starting with {marker} followed by the warehouse's error message."""

_FENCE = re.compile(r"```[ \t]*([A-Za-z0-9_-]*)[ \t]*\r?\n(.*?)```", re.DOTALL)
_INTEGER = re.compile(r"^[+-]?\d+$")
_NUMBER = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")
_BOOLEANS = {"true", "false"}


class DatasetError(Exception):
    def __init__(self, message: str, exit_code: int = paradime_api.EXIT_USAGE):
        super().__init__(message)
        self.exit_code = exit_code


def validate_name(name: str) -> str:
    # The name becomes a file name, so it must not be able to leave the project.
    if not NAME_PATTERN.match(name):
        raise DatasetError(
            "Dataset names use lowercase letters, digits, hyphens and underscores, "
            "start with a letter or digit, and are at most 64 characters."
        )
    return name


def manifest_path(project: Path) -> Path:
    return project / "data" / "manifest.json"


def load_manifest(project: Path) -> Dict[str, Any]:
    path = manifest_path(project)
    if not path.is_file():
        return {"version": MANIFEST_VERSION, "datasets": {}}
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest.setdefault("datasets", {})
    return manifest


def parse_csv(text: str) -> Tuple[List[str], List[List[str]]]:
    rows = [row for row in csv.reader(io.StringIO(text.strip("﻿\r\n") + "\n")) if row]
    if not rows:
        raise DatasetError("The CSV is empty: there is no header row.", EXIT_NO_CSV)
    header, body = rows[0], rows[1:]
    if len(set(header)) != len(header):
        raise DatasetError("The CSV header repeats a column name. Alias the columns in the SQL.", EXIT_NO_CSV)
    for number, row in enumerate(body, start=2):
        if len(row) != len(header):
            raise DatasetError(
                f"CSV line {number} has {len(row)} values but the header has {len(header)} columns.",
                EXIT_NO_CSV,
            )
    return header, body


def _is_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def _is_datetime(value: str) -> bool:
    if len(value) <= 10:
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00").replace(" ", "T", 1))
        return True
    except ValueError:
        return False


def infer_type(values: List[str]) -> str:
    """Return integer, number, boolean, date, datetime or string for a column."""
    present = [v.strip() for v in values if v is not None and v.strip() != ""]
    if not present:
        return "string"
    if all(v.lower() in _BOOLEANS for v in present):
        return "boolean"
    if all(_INTEGER.match(v) for v in present):
        return "integer"
    if all(_NUMBER.match(v) for v in present):
        return "number"
    if all(_is_date(v) for v in present):
        return "date"
    if all(_is_datetime(v) or _is_date(v) for v in present):
        return "datetime"
    return "string"


def describe_columns(header: List[str], rows: List[List[str]]) -> List[Dict[str, str]]:
    return [
        {"name": name, "type": infer_type([row[index] for row in rows])}
        for index, name in enumerate(header)
    ]


def extract_csv(messages: List[str]) -> str:
    """Take the CSV out of the agent's reply, newest message first."""
    for message in reversed(messages):
        for line in message.splitlines():
            if line.strip().startswith(ERROR_MARKER):
                raise DatasetError(
                    "The warehouse rejected the query: " + line.strip()[len(ERROR_MARKER):].strip(),
                    dino_agent.EXIT_RUN_FAILED,
                )
        blocks = _FENCE.findall(message)
        for language, body in blocks:
            if language.lower() == "csv":
                return body
        if len(blocks) == 1 and blocks[0][0].lower() in ("", "text", "plaintext"):
            return blocks[0][1]
    raise DatasetError(
        "The agent's reply had no ```csv block. Read the session with "
        "dino_agent.py status and ask it again, or run the query with the MCP run_sql_query tool.",
        EXIT_NO_CSV,
    )


def write_dataset(
    project: Path,
    name: str,
    sql: str,
    csv_text: str,
    row_limit: Optional[int],
    backend: str,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    header, rows = parse_csv(csv_text)
    (project / "queries").mkdir(parents=True, exist_ok=True)
    (project / "data").mkdir(parents=True, exist_ok=True)

    sql_file = Path("queries") / f"{name}.sql"
    csv_file = Path("data") / f"{name}.csv"
    (project / sql_file).write_text(sql.rstrip() + "\n", encoding="utf-8")
    with (project / csv_file).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)

    limit = row_limit or sql_guard.PARADIME_ROW_CAP
    entry: Dict[str, Any] = {
        "sql_file": sql_file.as_posix(),
        "csv_file": csv_file.as_posix(),
        "rows": len(rows),
        "columns": describe_columns(header, rows),
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "row_limit": limit,
        # A result as long as its limit was probably cut off there.
        "truncated": len(rows) >= limit,
        "backend": backend,
    }
    entry.update(extra or {})

    manifest = load_manifest(project)
    manifest["version"] = MANIFEST_VERSION
    manifest["datasets"][name] = entry
    manifest_path(project).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return entry


def profile_dataset(project: Path, name: str) -> Dict[str, Any]:
    manifest = load_manifest(project)
    entry = manifest["datasets"].get(name)
    if not entry:
        raise DatasetError(f"No dataset named '{name}' in {manifest_path(project)}.")
    header, rows = parse_csv((project / entry["csv_file"]).read_text(encoding="utf-8"))
    columns = []
    for index, column in enumerate(describe_columns(header, rows)):
        values = [row[index].strip() for row in rows]
        present = [v for v in values if v != ""]
        distinct = sorted(set(present))
        stats: Dict[str, Any] = {
            "name": column["name"],
            "type": column["type"],
            "nulls": len(values) - len(present),
            "distinct": len(distinct),
            "samples": distinct[:5],
        }
        if present and column["type"] in ("integer", "number"):
            numbers = [float(v) for v in present]
            stats.update(min=min(numbers), max=max(numbers), mean=sum(numbers) / len(numbers))
        elif present:
            stats.update(min=distinct[0], max=distinct[-1])
        columns.append(stats)
    return {
        "name": name,
        "rows": len(rows),
        "truncated": entry.get("truncated"),
        "fetched_at": entry.get("fetched_at"),
        "columns": columns,
    }


def _read_sql(args: argparse.Namespace) -> str:
    if bool(args.sql) == bool(args.sql_file):
        raise DatasetError("Pass exactly one of --sql or --sql-file.")
    if args.sql:
        return args.sql
    try:
        return Path(args.sql_file).read_text(encoding="utf-8")
    except OSError as error:
        raise DatasetError(f"Cannot read {args.sql_file}: {error}") from error


def _emit(value: Any) -> None:
    print(json.dumps(value, indent=2))


def cmd_fetch(args: argparse.Namespace) -> int:
    name = validate_name(args.name)
    guard = sql_guard.check(_read_sql(args), limit=args.limit, dialect=args.dialect)
    if not guard["allowed"] or not guard["read_only"]:
        _emit({"saved": False, "guard": guard})
        return EXIT_BLOCKED

    credentials = paradime_api.load_credentials(workspace_uid=args.workspace)
    prompt = AGENT_PROMPT.format(sql=guard["sql"], marker=ERROR_MARKER)
    accepted = dino_agent.trigger_run(credentials, prompt, agent=args.agent)
    session_id = accepted["agentSessionId"]
    print(f"DinoAI session {session_id}", file=sys.stderr)
    run = dino_agent.wait_for_turn(
        lambda: dino_agent.get_run(credentials, session_id), set(), args.timeout, args.poll_interval
    )
    if run.get("timed_out"):
        _emit({"saved": False, "agent_session_id": session_id, "status": run.get("status"), "timed_out": True})
        return dino_agent.EXIT_TIMEOUT
    messages = [m.get("content", "") for m in run.get("new_messages") or []]
    if run.get("status") != "COMPLETED":
        _emit({"saved": False, "agent_session_id": session_id, "status": run.get("status"), "messages": messages})
        return dino_agent.EXIT_RUN_FAILED

    entry = write_dataset(
        Path(args.dir),
        name,
        guard["sql"],
        extract_csv(messages),
        guard["limit"]["value"],
        backend="dinoai-agent",
        extra={"agent_session_id": session_id},
    )
    _emit({"saved": True, "name": name, "dataset": entry, "guard_warnings": guard["warnings"]})
    return paradime_api.EXIT_OK


def cmd_save(args: argparse.Namespace) -> int:
    name = validate_name(args.name)
    sql = _read_sql(args)
    try:
        csv_text = sys.stdin.read() if args.csv_file == "-" else Path(args.csv_file).read_text(encoding="utf-8")
    except OSError as error:
        raise DatasetError(f"Cannot read {args.csv_file}: {error}") from error
    # The query already ran; the guard is consulted only for the limit it carries.
    guard = sql_guard.check(sql, limit=args.limit, dialect=args.dialect)
    # A limit the guard would have added was not in the statement that ran, so
    # only Paradime's cap bounded that result.
    own_limit = None if guard["limit"]["applied"] else guard["limit"]["value"]
    row_limit = args.limit or own_limit
    entry = write_dataset(Path(args.dir), name, sql, csv_text, row_limit, backend=args.backend)
    _emit({"saved": True, "name": name, "dataset": entry})
    return paradime_api.EXIT_OK


def cmd_profile(args: argparse.Namespace) -> int:
    _emit(profile_dataset(Path(args.dir), validate_name(args.name)))
    return paradime_api.EXIT_OK


def cmd_list(args: argparse.Namespace) -> int:
    _emit(load_manifest(Path(args.dir)))
    return paradime_api.EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Store SQL query results as dataset snapshots.")
    parser.add_argument("--dir", default=".", help="Project directory holding queries/ and data/.")
    commands = parser.add_subparsers(dest="command", required=True)

    def add_query_options(command: argparse.ArgumentParser) -> None:
        command.add_argument("--name", required=True, help="Dataset name, used for the file names.")
        command.add_argument("--sql", help="The SQL statement.")
        command.add_argument("--sql-file", help="File holding the SQL statement.")
        command.add_argument("--limit", type=int, help="Row limit (default 100, at most 1000).")
        command.add_argument("--dialect", help="Warehouse type, for example snowflake or bigquery.")

    fetch = commands.add_parser("fetch", help="Run a query through a DinoAI agent and store the result.")
    add_query_options(fetch)
    fetch.add_argument("--agent", help="Named DinoAI agent to run the query. Default: an ad hoc agent.")
    fetch.add_argument("--workspace", help="Workspace UID for this request.")
    fetch.add_argument("--timeout", type=float, default=600, help="Seconds to wait for the agent.")
    fetch.add_argument("--poll-interval", type=float, default=5, help="Seconds between polls.")
    fetch.set_defaults(handler=cmd_fetch)

    save = commands.add_parser("save", help="Store CSV you already have, for example from MCP run_sql_query.")
    add_query_options(save)
    save.add_argument("--csv-file", required=True, help="CSV file, or - for stdin.")
    save.add_argument("--backend", default="mcp", help="Where the CSV came from (default mcp).")
    save.set_defaults(handler=cmd_save)

    profile = commands.add_parser("profile", help="Describe each column of a stored dataset.")
    profile.add_argument("--name", required=True)
    profile.set_defaults(handler=cmd_profile)

    listing = commands.add_parser("list", help="Print the manifest.")
    listing.set_defaults(handler=cmd_list)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args)
    except DatasetError as error:
        print(str(error), file=sys.stderr)
        return error.exit_code
    except paradime_api.CredentialsError as error:
        print(f"Paradime credentials: {error}", file=sys.stderr)
        return paradime_api.EXIT_CREDENTIALS
    except paradime_api.GraphQLError as error:
        print(f"Paradime API error: {error}", file=sys.stderr)
        return paradime_api.EXIT_GRAPHQL
    except paradime_api.TransportError as error:
        print(str(error), file=sys.stderr)
        return paradime_api.EXIT_TRANSPORT
    except (ValueError, OSError) as error:
        print(f"Usage error: {error}", file=sys.stderr)
        return paradime_api.EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
