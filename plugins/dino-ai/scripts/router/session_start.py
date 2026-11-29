#!/usr/bin/env python3
"""Session hook: tell the host agent the kit is here and how to reach Paradime.

Looks only at local state (environment variables, ~/.paradime/credentials,
whether the paradime CLI is on PATH). No network call, so it adds no delay
and sends nothing anywhere. Always exits 0.

Usage: session_start.py [claude|codex|cursor]
"""
from __future__ import annotations

import sys

import context

EVENT = "SessionStart"


def respond(host: str = "claude") -> str:
    if not context.routing_enabled():
        return "{}"
    return context.render(EVENT, context.session_context(), host)


def main() -> int:
    host = sys.argv[1] if len(sys.argv) > 1 else "claude"
    try:
        sys.stdin.close()
        print(respond(host))
    except Exception:  # noqa: BLE001  (never fail the session)
        print("{}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
