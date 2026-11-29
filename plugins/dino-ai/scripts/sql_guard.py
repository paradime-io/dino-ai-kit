#!/usr/bin/env python3
"""Check a SQL statement before it is sent to a warehouse through Paradime.

The guard is the kit's control point for ad hoc SQL. It:

- accepts exactly one statement;
- allows read-only statements and blocks everything else unless the caller
  passes --allow-write, which a skill does only after the user approved the
  exact statement;
- makes sure a row limit applies, adding one or lowering one that is too high.
  With --limit-argument it adds no LIMIT and returns the limit as a value,
  for a tool that takes it as an argument (the Paradime MCP tool
  run_sql_query); a LIMIT the statement already has stays in it.

It parses just enough SQL to do that: comments, string literals and quoted
identifiers are masked, then keywords are read by position and parenthesis
depth. It is a safety net in front of the warehouse's own permissions, not a
replacement for them.

Usage:
    sql_guard.py check --sql "select * from analytics.orders"
    sql_guard.py check --file query.sql --limit 500 --dialect snowflake
    sql_guard.py check --file query.sql --limit 500 --dialect snowflake --limit-argument
    echo "select 1" | sql_guard.py check --file -

Prints one JSON object. Exit code 0 when the statement may run, 1 when it is
blocked, 64 on bad usage.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

# Paradime returns at most this many rows from a query, whatever the SQL asks for.
PARADIME_ROW_CAP = 1000
DEFAULT_LIMIT = 100

DEFAULT_LIMIT_ENV = "DINO_SQL_DEFAULT_LIMIT"
MAX_LIMIT_ENV = "DINO_SQL_MAX_LIMIT"

READ_ONLY_STARTS = {"SELECT", "WITH", "SHOW", "DESCRIBE", "DESC", "EXPLAIN", "VALUES", "TABLE", "LIST"}
ROW_RETURNING_STARTS = {"SELECT", "WITH", "VALUES", "TABLE"}

# Statements that change data, objects, access or session state. Found
# anywhere outside a string, they make the statement a write: a CTE can wrap
# an INSERT, and EXPLAIN ANALYZE runs what it explains.
WRITE_KEYWORDS = {
    "INSERT", "UPDATE", "DELETE", "MERGE", "UPSERT", "REPLACE", "TRUNCATE",
    "CREATE", "ALTER", "DROP", "RENAME", "COMMENT",
    "GRANT", "REVOKE",
    "COPY", "PUT", "GET", "REMOVE", "UNLOAD", "LOAD", "EXPORT", "IMPORT",
    "CALL", "EXECUTE", "EXEC", "USE", "SET", "UNSET", "RESET",
    "BEGIN", "COMMIT", "ROLLBACK", "VACUUM", "ANALYZE", "OPTIMIZE", "REFRESH",
    "UNDROP", "CLONE", "KILL", "MSCK",
    # SELECT ... INTO creates a table on SQL Server, Redshift and Postgres.
    "INTO",
}

# These dialects have no LIMIT clause, so the guard leaves the row count to
# TOP in the query and to Paradime's own cap.
NO_LIMIT_CLAUSE_DIALECTS = {"tsql", "sqlserver", "fabric", "synapse"}

_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_$]*")
_TRAILING_LIMIT = re.compile(r"\bLIMIT\s+(\d+)\s*$", re.IGNORECASE)


def mask(
    sql: str,
    backslash_escapes: bool = True,
    dollar_quotes: bool = True,
    hash_comments: bool = False,
) -> str:
    """Blank out comments, string literals and quoted identifiers, keeping every offset.

    Warehouses disagree on three points: whether a backslash escapes a quote
    inside a string, whether $$ opens a string, and whether # starts a comment.
    The flags pick one reading; `check` tries them all.
    """
    out = list(sql)
    i, n = 0, len(sql)

    def blank(start: int, end: int) -> None:
        for k in range(start, min(end, n)):
            if out[k] != "\n":
                out[k] = " "

    while i < n:
        two = sql[i:i + 2]
        ch = sql[i]
        if two == "--" or (hash_comments and ch == "#"):
            end = sql.find("\n", i)
            end = n if end == -1 else end
            blank(i, end)
            i = end
        elif two == "/*":
            end = sql.find("*/", i + 2)
            end = n if end == -1 else end + 2
            blank(i, end)
            i = end
        elif dollar_quotes and two == "$$":
            end = sql.find("$$", i + 2)
            end = n if end == -1 else end + 2
            blank(i, end)
            i = end
        elif ch in "'\"`":
            j = i + 1
            while j < n:
                if backslash_escapes and sql[j] == "\\" and ch == "'" and j + 1 < n:
                    j += 2
                elif sql[j] == ch:
                    if j + 1 < n and sql[j + 1] == ch:
                        j += 2
                    else:
                        break
                else:
                    j += 1
            end = min(j + 1, n)
            # Keep the delimiters so a literal still separates the words around it.
            blank(i + 1, end - 1)
            i = end
        else:
            i += 1
    return "".join(out)


# Every reading of the three points above. The first is the one used to
# rewrite the statement; the rest only make the verdict stricter.
MASK_VARIANTS = [
    {"backslash_escapes": b, "dollar_quotes": d, "hash_comments": h}
    for b in (True, False)
    for d in (True, False)
    for h in (False, True)
]


def split_statements(sql: str, masked: str) -> List[Tuple[str, str]]:
    """Split on semicolons outside strings and comments. Offsets in each pair line up."""
    statements: List[Tuple[str, str]] = []
    start = 0
    for index, ch in enumerate(masked + ";"):
        if ch == ";":
            raw, clean = sql[start:index], masked[start:index]
            if clean.strip():
                statements.append((raw, clean))
            start = index + 1
    return statements


def keywords_by_depth(masked: str) -> List[Tuple[str, int, int]]:
    """Return (WORD, parenthesis depth, offset) for each bare word."""
    words: List[Tuple[str, int, int]] = []
    depth = 0
    i, n = 0, len(masked)
    while i < n:
        ch = masked[i]
        if ch == "(":
            depth += 1
            i += 1
        elif ch == ")":
            depth = max(0, depth - 1)
            i += 1
        else:
            match = _WORD.match(masked, i)
            if match and (i == 0 or not (masked[i - 1].isalnum() or masked[i - 1] in "_.$@")):
                words.append((match.group(0).upper(), depth, i))
                i = match.end()
            else:
                i += 1
    return words


def _has_top_level_limit(words: List[Tuple[str, int, int]]) -> bool:
    top = [word for word, depth, _ in words if depth == 0]
    if "LIMIT" in top or "TOP" in top:
        return True
    return any(a == "FETCH" and b in ("FIRST", "NEXT") for a, b in zip(top, top[1:]))


def resolve_limits(env: Mapping[str, str], requested: Optional[int]) -> Tuple[int, int]:
    """Return (limit to apply, highest limit allowed)."""

    def read(name: str, fallback: int) -> int:
        try:
            value = int(env.get(name, ""))
        except ValueError:
            return fallback
        return value if value > 0 else fallback

    max_limit = min(read(MAX_LIMIT_ENV, PARADIME_ROW_CAP), PARADIME_ROW_CAP)
    limit = requested if requested and requested > 0 else read(DEFAULT_LIMIT_ENV, DEFAULT_LIMIT)
    return min(limit, max_limit), max_limit


def check(
    sql: str,
    limit: Optional[int] = None,
    dialect: Optional[str] = None,
    allow_write: bool = False,
    env: Optional[Mapping[str, str]] = None,
    limit_argument: bool = False,
) -> Dict[str, Any]:
    env = os.environ if env is None else env
    apply_limit, max_limit = resolve_limits(env, limit)
    result: Dict[str, Any] = {
        "allowed": False,
        "statement_type": None,
        "read_only": False,
        "sql": None,
        "limit": {"applied": False, "value": None, "max": max_limit, "note": None, "argument": limit_argument},
        "reasons": [],
        "warnings": [],
    }

    # Judge the statement under every reading of the SQL, so text that one
    # warehouse treats as a string or comment cannot hide a second statement
    # or a write from the guard on another.
    readings = []
    for variant in MASK_VARIANTS:
        masked = mask(sql, **variant)
        readings.append(split_statements(sql, masked))
    most = max(len(statements) for statements in readings)
    if most == 0:
        result["reasons"].append("No SQL statement found.")
        return result
    if most > 1:
        result["reasons"].append(
            f"Found {most} statements. Send one statement at a time so each can be reviewed."
        )
        return result

    statement, clean = readings[0][0] if readings[0] else next(r for r in readings if r)[0]
    words = keywords_by_depth(clean)
    if not words:
        result["reasons"].append("No SQL keyword found.")
        return result

    first = words[0][0]
    result["statement_type"] = first
    write_words = set()
    starts = set()
    for statements in readings:
        for _, variant_clean in statements:
            variant_words = keywords_by_depth(variant_clean)
            if variant_words:
                starts.add(variant_words[0][0])
            write_words.update(
                word
                for word, _, _ in variant_words
                if word in WRITE_KEYWORDS and not _only_used_as_function(word, variant_words, variant_clean)
            )
    read_only = starts <= READ_ONLY_STARTS and not write_words
    result["read_only"] = read_only

    if not read_only:
        what = ", ".join(sorted(write_words)) or first
        if not allow_write:
            result["reasons"].append(
                f"Not a read-only statement ({what}). Show the user the exact statement and get "
                "explicit approval before running it with --allow-write. If the word is a column "
                "name, quote it as an identifier."
            )
            return result
        result["warnings"].append(f"Write statement approved by the caller ({what}).")
        result["allowed"] = True
        result["sql"] = statement.strip()
        result["limit"]["note"] = "No row limit is added to a write statement."
        return result

    result["allowed"] = True
    result["sql"] = statement.strip()

    if first not in ROW_RETURNING_STARTS:
        result["limit"]["note"] = f"{first} output is capped by Paradime at {PARADIME_ROW_CAP} rows."
        if limit_argument:
            # The tool needs a limit even here, or it applies its own small default.
            result["limit"].update(applied=True, value=apply_limit)
            result["warnings"].append(
                f"run_sql_query runs the statement inside an outer SELECT, so {first} fails through it. "
                "Query the warehouse's INFORMATION_SCHEMA views instead."
            )
        return result

    if limit_argument:
        return _limit_as_argument(result, statement, clean, words, apply_limit, max_limit)

    if (dialect or "").lower() in NO_LIMIT_CLAUSE_DIALECTS:
        result["limit"]["note"] = (
            f"This dialect has no LIMIT clause. Use SELECT TOP {apply_limit}; "
            f"Paradime caps results at {PARADIME_ROW_CAP} rows."
        )
        if not _has_top_level_limit(words):
            result["warnings"].append(f"No TOP clause. Add SELECT TOP {apply_limit} to bound the result.")
        return result

    trailing = _TRAILING_LIMIT.search(clean.rstrip())
    if trailing and int(trailing.group(1)) > max_limit:
        cut = len(clean.rstrip()) - len(trailing.group(0))
        result["sql"] = f"{statement[:cut].strip()} LIMIT {max_limit}"
        result["limit"].update(
            applied=True, value=max_limit, note=f"Lowered LIMIT {trailing.group(1)} to the maximum of {max_limit}."
        )
    elif trailing:
        result["limit"].update(value=int(trailing.group(1)), note="The statement already has a LIMIT.")
    elif _has_top_level_limit(words):
        result["limit"]["note"] = (
            f"The statement already bounds its rows. Paradime caps results at {PARADIME_ROW_CAP} rows."
        )
    else:
        result["sql"] = f"{statement.strip()}\nLIMIT {apply_limit}"
        result["limit"].update(applied=True, value=apply_limit, note=f"Added LIMIT {apply_limit}.")

    if re.search(r"\bSELECT\s+\*", clean, re.IGNORECASE):
        result["warnings"].append("SELECT * reads every column. Name the columns you need.")
    return result


def _limit_as_argument(
    result: Dict[str, Any],
    statement: str,
    clean: str,
    words: List[Tuple[str, int, int]],
    apply_limit: int,
    max_limit: int,
) -> Dict[str, Any]:
    """Return the row limit as `limit.value` for the tool's limit argument, adding no LIMIT.

    A LIMIT, TOP or FETCH the statement already has stays in the SQL: next to its ORDER BY it
    decides which rows are kept (a top 10), which a limit applied outside the statement cannot.
    """
    result["limit"]["applied"] = True
    trailing = _TRAILING_LIMIT.search(clean.rstrip())
    if trailing and int(trailing.group(1)) > max_limit:
        cut = len(clean.rstrip()) - len(trailing.group(0))
        result["sql"] = f"{statement[:cut].strip()} LIMIT {max_limit}"
        result["limit"].update(
            value=max_limit, note=f"Lowered LIMIT {trailing.group(1)} to {max_limit}. Pass limit {max_limit} to the tool."
        )
    elif trailing:
        value = int(trailing.group(1))
        result["limit"].update(value=value, note=f"Kept the statement's LIMIT {value}. Pass limit {value} to the tool.")
    else:
        result["limit"].update(value=apply_limit, note=f"Pass limit {apply_limit} to the tool.")
    if re.search(r"\bSELECT\s+\*", clean, re.IGNORECASE):
        result["warnings"].append("SELECT * reads every column. Name the columns you need.")
    return result


def _only_used_as_function(word: str, words: List[Tuple[str, int, int]], clean: str) -> bool:
    """True when every use of `word` is a call such as REPLACE(x, 'a', 'b')."""
    if word not in {"REPLACE", "GET"}:
        return False
    for candidate, _, offset in words:
        if candidate != word:
            continue
        rest = clean[offset + len(word):].lstrip()
        if not rest.startswith("("):
            return False
    return True


def _read_sql(args: argparse.Namespace) -> str:
    if bool(args.sql) == bool(args.file):
        raise ValueError("Pass exactly one of --sql or --file.")
    if args.sql:
        return args.sql
    return sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Check a SQL statement before running it through Paradime.")
    commands = parser.add_subparsers(dest="command", required=True)
    check_parser = commands.add_parser("check", help="Classify the statement and apply a row limit.")
    check_parser.add_argument("--sql", help="The SQL statement.")
    check_parser.add_argument("--file", help="File holding the statement, or - for stdin.")
    check_parser.add_argument("--limit", type=int, help=f"Row limit to apply (default {DEFAULT_LIMIT}).")
    check_parser.add_argument("--dialect", help="Warehouse type, for example snowflake, bigquery or tsql.")
    check_parser.add_argument(
        "--limit-argument",
        action="store_true",
        help="Add no LIMIT and return the row limit as limit.value, for a tool that takes it as an "
        "argument (the Paradime MCP tool run_sql_query). A LIMIT already in the statement stays.",
    )
    check_parser.add_argument(
        "--allow-write",
        action="store_true",
        help="Allow a statement that is not read-only. Only after the user approved that exact statement.",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        sql = _read_sql(args)
    except (ValueError, OSError) as error:
        print(f"Usage error: {error}", file=sys.stderr)
        return 64
    result = check(
        sql,
        limit=args.limit,
        dialect=args.dialect,
        allow_write=args.allow_write,
        limit_argument=args.limit_argument,
    )
    print(json.dumps(result, indent=2))
    return 0 if result["allowed"] else 1


if __name__ == "__main__":
    sys.exit(main())
