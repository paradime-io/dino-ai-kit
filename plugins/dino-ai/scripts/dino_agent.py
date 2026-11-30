#!/usr/bin/env python3
"""Run DinoAI programmable agents through the Paradime GraphQL API.

This is how the kit hands work to Paradime when the host agent has no
Paradime MCP tools: the DinoAI agent runs inside the workspace, with its
warehouse connection, repository and tools, and only its answer comes back.

Usage:
    dino_agent.py run --message "Which models have no tests?"
    dino_agent.py run --agent data-quality-checker --message "Focus on stg_orders"
    dino_agent.py send --session <id> --message "Now also check stg_customers"
    dino_agent.py status --session <id> --steps

`run` and `send` wait for the turn to finish unless --no-wait is passed.
Output is one JSON object on stdout. The API key needs the "DinoAI agent
API" capability.

Exit codes: those of paradime_api.py, plus 5 when the run failed, expired
or was stopped, and 6 when it was still running at the timeout.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any, Callable, Dict, List, Optional

import paradime_api
from paradime_api import (
    Credentials,
    CredentialsError,
    GraphQLError,
    TransportError,
    execute,
    load_credentials,
)

EXIT_RUN_FAILED = 5
EXIT_TIMEOUT = 6

FINISHED = ("COMPLETED", "FAILED", "STOPPED")
NEVER_STARTED = "EXPIRED"

TRIGGER_MUTATION = """
mutation TriggerDinoaiAgentRun(
  $agent: String
  $message: String
  $baseBranch: String
  $modelFamily: String
) {
  triggerDinoaiAgentRun(
    agent: $agent
    message: $message
    baseBranch: $baseBranch
    modelFamily: $modelFamily
  ) {
    ok
    agentSessionId
    status
    warning
  }
}
"""

SEND_MUTATION = """
mutation SendDinoaiAgentMessage($agentSessionId: String!, $message: String!) {
  sendDinoaiAgentMessage(agentSessionId: $agentSessionId, message: $message) {
    ok
    agentSessionId
    status
  }
}
"""

RUN_QUERY = """
query DinoaiAgentRun($id: String!) {
  dinoaiAgentRun(agentSessionId: $id) {
    ok
    agentSessionId
    status
    messages { ts role content }
    childSessionIds
    workspaceUid
  }
}
"""

RUN_WITH_STEPS_QUERY = """
query DinoaiAgentRun($id: String!, $after: Int, $includeToolIo: Boolean, $maxChars: Int) {
  dinoaiAgentRun(agentSessionId: $id) {
    ok
    agentSessionId
    status
    messages { ts role content }
    steps(after: $after, includeToolIo: $includeToolIo, maxChars: $maxChars) {
      index
      role
      toolName
      toolInput
      content
      truncated
    }
    startupSteps { label done }
    childSessionIds
    workspaceUid
  }
}
"""


def trigger_run(
    credentials: Credentials,
    message: Optional[str],
    agent: Optional[str] = None,
    base_branch: Optional[str] = None,
    model_family: Optional[str] = None,
) -> Dict[str, Any]:
    if not (agent or message):
        raise ValueError("Pass --agent, --message or both.")
    variables = {
        "agent": agent,
        "message": message,
        "baseBranch": base_branch,
        "modelFamily": model_family,
    }
    data = execute(credentials, TRIGGER_MUTATION, {k: v for k, v in variables.items() if v})
    return data["triggerDinoaiAgentRun"]


def send_message(credentials: Credentials, session_id: str, message: str) -> Dict[str, Any]:
    data = execute(credentials, SEND_MUTATION, {"agentSessionId": session_id, "message": message})
    return data["sendDinoaiAgentMessage"]


def get_run(
    credentials: Credentials,
    session_id: str,
    steps: bool = False,
    after: Optional[int] = None,
    include_tool_io: bool = False,
    max_chars: Optional[int] = None,
) -> Dict[str, Any]:
    if not steps:
        return execute(credentials, RUN_QUERY, {"id": session_id})["dinoaiAgentRun"]
    variables: Dict[str, Any] = {"id": session_id, "includeToolIo": include_tool_io}
    if after is not None:
        variables["after"] = after
    if max_chars is not None:
        variables["maxChars"] = max_chars
    return execute(credentials, RUN_WITH_STEPS_QUERY, variables)["dinoaiAgentRun"]


def _agent_messages(run: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [m for m in run.get("messages") or [] if str(m.get("role", "")).lower() != "user"]


def wait_for_turn(
    fetch: Callable[[], Dict[str, Any]],
    seen_ts: set,
    timeout: float,
    poll_interval: float,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> Dict[str, Any]:
    """Poll until this turn ends, and return the run with `new_messages` and `timed_out`.

    A session that already finished an earlier turn still reports that turn's
    terminal status until the new one starts. So COMPLETED and FAILED only
    count once a message that was not there before has arrived, and STOPPED
    once the turn was seen to start. EXPIRED means the agent never started,
    so no message will come.
    """
    deadline = clock() + timeout
    turn_started = False
    while True:
        run = fetch()
        status = str(run.get("status", ""))
        new_messages = [m for m in _agent_messages(run) if m.get("ts") not in seen_ts]
        finished = status in FINISHED
        turn_started = turn_started or not finished or bool(new_messages)

        done = (
            status == NEVER_STARTED
            or (status == "STOPPED" and turn_started)
            or (finished and bool(new_messages))
        )
        if done or clock() >= deadline:
            run["new_messages"] = new_messages
            run["timed_out"] = not done
            return run
        sleep(poll_interval)


def _result_exit_code(run: Dict[str, Any]) -> int:
    if run.get("timed_out"):
        return EXIT_TIMEOUT
    if run.get("status") == "COMPLETED":
        return paradime_api.EXIT_OK
    return EXIT_RUN_FAILED


def _report(run: Dict[str, Any], warning: Optional[str] = None) -> Dict[str, Any]:
    new_messages = run.get("new_messages")
    messages = new_messages if new_messages is not None else _agent_messages(run)
    report: Dict[str, Any] = {
        "agent_session_id": run.get("agentSessionId"),
        "status": run.get("status"),
        "timed_out": bool(run.get("timed_out")),
        "messages": [m.get("content", "") for m in messages],
        "child_session_ids": run.get("childSessionIds") or [],
        "workspace_uid": run.get("workspaceUid"),
    }
    if warning:
        report["warning"] = warning
    if "steps" in run:
        report["steps"] = run.get("steps")
        report["startup_steps"] = run.get("startupSteps")
    if run.get("timed_out"):
        report["hint"] = (
            "The run is still going in Paradime. Check it later with: "
            f"dino_agent.py status --session {run.get('agentSessionId')}"
        )
    return report


def _emit(value: Any) -> None:
    print(json.dumps(value, indent=2))


def cmd_run(args: argparse.Namespace) -> int:
    credentials = load_credentials(workspace_uid=args.workspace)
    accepted = trigger_run(credentials, args.message, args.agent, args.base_branch, args.model_family)
    session_id = accepted["agentSessionId"]
    if args.no_wait:
        _emit({"agent_session_id": session_id, "status": accepted.get("status"), "warning": accepted.get("warning")})
        return paradime_api.EXIT_OK
    # Print the session up front so an interrupted wait can still be resumed.
    print(f"DinoAI session {session_id}", file=sys.stderr)
    run = wait_for_turn(lambda: get_run(credentials, session_id), set(), args.timeout, args.poll_interval)
    _emit(_report(run, accepted.get("warning")))
    return _result_exit_code(run)


def cmd_send(args: argparse.Namespace) -> int:
    credentials = load_credentials(workspace_uid=args.workspace)
    seen_ts = {m.get("ts") for m in get_run(credentials, args.session).get("messages") or []}
    accepted = send_message(credentials, args.session, args.message)
    if args.no_wait:
        _emit({"agent_session_id": args.session, "status": accepted.get("status")})
        return paradime_api.EXIT_OK
    run = wait_for_turn(lambda: get_run(credentials, args.session), seen_ts, args.timeout, args.poll_interval)
    _emit(_report(run))
    return _result_exit_code(run)


def cmd_status(args: argparse.Namespace) -> int:
    credentials = load_credentials(workspace_uid=args.workspace)
    run = get_run(
        credentials,
        args.session,
        steps=args.steps,
        after=args.after,
        include_tool_io=args.include_tool_io,
        max_chars=args.max_chars,
    )
    _emit(_report(run))
    return paradime_api.EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run DinoAI programmable agents.")
    parser.add_argument("--workspace", help="Workspace UID for this request.")
    commands = parser.add_subparsers(dest="command", required=True)

    def add_wait_options(command: argparse.ArgumentParser) -> None:
        command.add_argument("--no-wait", action="store_true", help="Return as soon as the run is queued.")
        command.add_argument("--timeout", type=float, default=900, help="Seconds to wait for the turn.")
        command.add_argument("--poll-interval", type=float, default=5, help="Seconds between polls.")

    run = commands.add_parser("run", help="Start a new agent session.")
    run.add_argument("--message", help="Prompt for the agent.")
    run.add_argument("--agent", help="Named agent: the file name under .dinoai/agents/ without .yml.")
    run.add_argument("--base-branch", help="Git branch or commit the run starts from.")
    run.add_argument("--model-family", help="Model family slug for this run.")
    add_wait_options(run)
    run.set_defaults(handler=cmd_run)

    send = commands.add_parser("send", help="Send a follow-up to a session.")
    send.add_argument("--session", required=True, help="Agent session ID.")
    send.add_argument("--message", required=True, help="Follow-up message.")
    add_wait_options(send)
    send.set_defaults(handler=cmd_send)

    status = commands.add_parser("status", help="Read the state of a session.")
    status.add_argument("--session", required=True, help="Agent session ID.")
    status.add_argument("--steps", action="store_true", help="Include each step and the start-up checklist.")
    status.add_argument("--after", type=int, help="With --steps, only steps after this index.")
    status.add_argument(
        "--include-tool-io",
        action="store_true",
        help="With --steps, include tool inputs and outputs. They can hold raw query results.",
    )
    status.add_argument("--max-chars", type=int, help="With --steps, cut step text at this length (at most 20000).")
    status.set_defaults(handler=cmd_status)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args)
    except CredentialsError as error:
        print(f"Paradime credentials: {error}", file=sys.stderr)
        return paradime_api.EXIT_CREDENTIALS
    except GraphQLError as error:
        print(f"Paradime API error: {error}", file=sys.stderr)
        return paradime_api.EXIT_GRAPHQL
    except TransportError as error:
        print(str(error), file=sys.stderr)
        return paradime_api.EXIT_TRANSPORT
    except ValueError as error:
        print(f"Usage error: {error}", file=sys.stderr)
        return paradime_api.EXIT_USAGE
    except KeyboardInterrupt:
        print("Stopped waiting. The run continues in Paradime.", file=sys.stderr)
        return EXIT_TIMEOUT


if __name__ == "__main__":
    sys.exit(main())
