#!/usr/bin/env python3
"""Paradime GraphQL API client for the DinoAI Kit skills.

Standard library only, so it runs wherever the host agent has Python 3.11+,
without installing the paradime-io SDK (which needs Python 3.11+).

Credentials are resolved in this order and are never printed:

1. Environment variables: PARADIME_API_ENDPOINT, PARADIME_API_SECRET,
   PARADIME_WORKSPACE_UID and, for legacy workspace keys, PARADIME_API_KEY.
   The unprefixed names the Paradime CLI accepts (API_ENDPOINT, ...) work too.
2. ~/.paradime/credentials, the file `paradime login` writes.

Usage:
    paradime_api.py check
    paradime_api.py workspaces
    paradime_api.py graphql --query-file q.graphql --variables '{"first": 10}'
    paradime_api.py graphql --query 'query { apiKeyIdentity { isValid } }'
    paradime_api.py graphql --no-workspace --query-file CreateWorkspace.graphql --variables '{...}'

Exit codes: 0 ok, 2 credentials missing or invalid, 3 transport or HTTP
error, 4 the API answered with GraphQL errors, 64 bad usage.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional
from urllib.parse import urlparse

KIT_VERSION = "0.1.0"

EXIT_OK = 0
EXIT_CREDENTIALS = 2
EXIT_TRANSPORT = 3
EXIT_GRAPHQL = 4
EXIT_USAGE = 64

# Bearer tokens: account keys select a workspace per request, workspace
# tokens are already bound to one. Anything else is a legacy key and secret.
ACCOUNT_TOKEN_PREFIX = "prdm_cmp_"
WORKSPACE_TOKEN_PREFIX = "prdm_wsp_"
WORKSPACE_HEADER = "X-Paradime-Workspace"

TRUSTED_HOST_SUFFIX = ".paradime.io"
ALLOW_CUSTOM_ENDPOINT_ENV = "PARADIME_ALLOW_CUSTOM_ENDPOINT"

SETUP_HINT = (
    "Set PARADIME_API_ENDPOINT, PARADIME_API_SECRET and PARADIME_WORKSPACE_UID, "
    "or run `paradime login`. The paradime-connect skill walks through it."
)


class CredentialsError(Exception):
    """Credentials are missing or cannot be used."""


class TransportError(Exception):
    """The request did not produce a GraphQL response."""


class GraphQLError(Exception):
    """The API answered, with an `errors` array."""

    def __init__(self, errors: List[Any], data: Any = None):
        super().__init__(_first_error_message(errors))
        self.errors = errors
        self.data = data


@dataclass(frozen=True)
class Credentials:
    api_endpoint: str
    api_secret: str
    api_key: Optional[str] = None
    workspace_uid: Optional[str] = None
    source: str = "environment"

    @property
    def is_bearer(self) -> bool:
        return self.api_secret.startswith((ACCOUNT_TOKEN_PREFIX, WORKSPACE_TOKEN_PREFIX))

    @property
    def key_type(self) -> str:
        if self.api_secret.startswith(ACCOUNT_TOKEN_PREFIX):
            return "account"
        if self.api_secret.startswith(WORKSPACE_TOKEN_PREFIX):
            return "workspace-token"
        return "workspace-legacy"

    def headers(self, workspace_uid: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "User-Agent": f"dino-ai-kit/{KIT_VERSION}",
        }
        if self.is_bearer:
            headers["Authorization"] = f"Bearer {self.api_secret}"
        else:
            headers["X-API-KEY"] = self.api_key or ""
            headers["X-API-SECRET"] = self.api_secret
        workspace = workspace_uid or self.workspace_uid
        if workspace:
            headers[WORKSPACE_HEADER] = workspace
        return headers


def credentials_path(home: Optional[Path] = None) -> Path:
    return (home or Path.home()) / ".paradime" / "credentials"


def parse_credentials_file(text: str) -> Dict[str, str]:
    """Parse the KEY=value lines `paradime login` writes."""
    values: Dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def _lookup(name: str, env: Mapping[str, str], file_values: Mapping[str, str]) -> tuple:
    """Return (value, source) for a setting, the PARADIME_ name winning."""
    for source_name, source in (("environment", env), ("credentials file", file_values)):
        for key in (f"PARADIME_{name}", name):
            value = source.get(key)
            if value:
                return value, source_name
    return None, None


def validate_endpoint(endpoint: str, env: Mapping[str, str]) -> None:
    """Refuse to send an API key anywhere but Paradime over HTTPS."""
    parsed = urlparse(endpoint)
    if parsed.scheme != "https" or not parsed.hostname:
        raise CredentialsError("PARADIME_API_ENDPOINT must be an https:// URL.")
    host = parsed.hostname.lower()
    trusted = host == TRUSTED_HOST_SUFFIX[1:] or host.endswith(TRUSTED_HOST_SUFFIX)
    if not trusted and env.get(ALLOW_CUSTOM_ENDPOINT_ENV) != "1":
        raise CredentialsError(
            f"PARADIME_API_ENDPOINT host '{host}' is not under paradime.io. "
            f"Set {ALLOW_CUSTOM_ENDPOINT_ENV}=1 if this is your private Paradime deployment."
        )


def load_credentials(
    env: Optional[Mapping[str, str]] = None,
    home: Optional[Path] = None,
    workspace_uid: Optional[str] = None,
) -> Credentials:
    env = os.environ if env is None else env
    file_values: Dict[str, str] = {}
    path = credentials_path(home)
    if path.is_file():
        try:
            file_values = parse_credentials_file(path.read_text(encoding="utf-8"))
        except OSError as error:
            raise CredentialsError(f"Cannot read {path}: {error}") from error

    endpoint, _ = _lookup("API_ENDPOINT", env, file_values)
    secret, source = _lookup("API_SECRET", env, file_values)
    key, _ = _lookup("API_KEY", env, file_values)
    workspace, _ = _lookup("WORKSPACE_UID", env, file_values)
    workspace = workspace_uid or workspace

    missing = [
        name
        for name, value in (("PARADIME_API_ENDPOINT", endpoint), ("PARADIME_API_SECRET", secret))
        if not value
    ]
    if missing:
        raise CredentialsError(f"Missing {' and '.join(missing)}. {SETUP_HINT}")

    credentials = Credentials(
        api_endpoint=endpoint,
        api_secret=secret,
        api_key=key,
        workspace_uid=workspace,
        source=source or "environment",
    )
    if not credentials.is_bearer and not key:
        raise CredentialsError(
            "PARADIME_API_KEY is required with a legacy workspace API secret. "
            "Account API keys (prdm_cmp_...) need only PARADIME_API_SECRET and PARADIME_WORKSPACE_UID."
        )
    validate_endpoint(endpoint, env)
    return credentials


def _first_error_message(errors: Any) -> str:
    try:
        return str(errors[0]["message"])
    except (IndexError, KeyError, TypeError):
        return str(errors)


def execute(
    credentials: Credentials,
    query: str,
    variables: Optional[Dict[str, Any]] = None,
    workspace_uid: Optional[str] = None,
    timeout: int = 60,
) -> Dict[str, Any]:
    """POST one GraphQL document and return its `data`."""
    body = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    request = urllib.request.Request(
        credentials.api_endpoint,
        data=body,
        headers=credentials.headers(workspace_uid),
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        raw = error.read().decode("utf-8", "replace")
        # GraphQL servers may answer a failed operation with 4xx and an errors body.
        try:
            payload = json.loads(raw)
        except ValueError:
            payload = None
        if isinstance(payload, dict) and payload.get("errors"):
            raise GraphQLError(payload["errors"], payload.get("data")) from error
        hint = " Check the API key and its capabilities." if error.code in (401, 403) else ""
        raise TransportError(f"HTTP {error.code} from the Paradime API.{hint}") from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise TransportError(f"Cannot reach the Paradime API: {error}") from error

    try:
        payload = json.loads(raw)
    except ValueError as error:
        raise TransportError("The Paradime API returned a response that is not JSON.") from error
    if isinstance(payload, dict) and payload.get("errors"):
        raise GraphQLError(payload["errors"], payload.get("data"))
    if not isinstance(payload, dict):
        raise TransportError("The Paradime API returned an unexpected response shape.")
    return payload.get("data") or {}


IDENTITY_QUERY = "query { apiKeyIdentity { isValid capabilities } }"
WORKSPACES_QUERY = "query { listWorkspaces { workspaces { name uid } } }"


def _read_json_argument(inline: Optional[str], file_path: Optional[str], label: str) -> Dict[str, Any]:
    if inline and file_path:
        raise ValueError(f"Pass --{label} or --{label}-file, not both.")
    text = inline
    if file_path:
        text = sys.stdin.read() if file_path == "-" else Path(file_path).read_text(encoding="utf-8")
    if not text:
        return {}
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError(f"--{label} must be a JSON object.")
    return value


def _emit(value: Any) -> None:
    print(json.dumps(value, indent=2, sort_keys=False))


def cmd_check(args: argparse.Namespace) -> int:
    credentials = load_credentials(workspace_uid=args.workspace)
    identity = execute(credentials, IDENTITY_QUERY, timeout=args.timeout).get("apiKeyIdentity") or {}
    _emit(
        {
            "ok": bool(identity.get("isValid")),
            "key_type": credentials.key_type,
            "credentials_source": credentials.source,
            "api_host": urlparse(credentials.api_endpoint).hostname,
            "workspace_uid": credentials.workspace_uid,
            "capabilities": identity.get("capabilities") or [],
        }
    )
    return EXIT_OK if identity.get("isValid") else EXIT_CREDENTIALS


def cmd_workspaces(args: argparse.Namespace) -> int:
    credentials = load_credentials()
    _emit(execute(credentials, WORKSPACES_QUERY, timeout=args.timeout))
    return EXIT_OK


def cmd_graphql(args: argparse.Namespace) -> int:
    if bool(args.query) == bool(args.query_file):
        raise ValueError("Pass exactly one of --query or --query-file.")
    query = args.query or Path(args.query_file).read_text(encoding="utf-8")
    variables = _read_json_argument(args.variables, args.variables_file, "variables")
    if args.no_workspace and args.workspace:
        raise ValueError("Pass --workspace or --no-workspace, not both.")
    credentials = load_credentials(workspace_uid=args.workspace)
    if args.no_workspace:
        # Account-level operations such as createWorkspace take no workspace header.
        credentials = replace(credentials, workspace_uid=None)
    _emit({"data": execute(credentials, query, variables, timeout=args.timeout)})
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Call the Paradime GraphQL API.")
    parser.add_argument("--timeout", type=int, default=60, help="Request timeout in seconds.")
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="Validate the API key and list its capabilities.")
    check.add_argument("--workspace", help="Workspace UID to check instead of the configured one.")
    check.set_defaults(handler=cmd_check)

    workspaces = commands.add_parser("workspaces", help="List the workspaces in the account.")
    workspaces.set_defaults(handler=cmd_workspaces)

    graphql = commands.add_parser("graphql", help="Run one GraphQL query or mutation.")
    graphql.add_argument("--query", help="GraphQL document.")
    graphql.add_argument("--query-file", help="File holding the GraphQL document.")
    graphql.add_argument("--variables", help="Variables as a JSON object.")
    graphql.add_argument("--variables-file", help="File holding the variables, or - for stdin.")
    graphql.add_argument("--workspace", help="Workspace UID for this request.")
    graphql.add_argument(
        "--no-workspace",
        action="store_true",
        help=f"Send no {WORKSPACE_HEADER} header, for account-level operations such as createWorkspace.",
    )
    graphql.set_defaults(handler=cmd_graphql)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args)
    except CredentialsError as error:
        print(f"Paradime credentials: {error}", file=sys.stderr)
        return EXIT_CREDENTIALS
    except GraphQLError as error:
        print(json.dumps({"errors": error.errors, "data": error.data}, indent=2))
        print(f"Paradime API error: {error}", file=sys.stderr)
        return EXIT_GRAPHQL
    except TransportError as error:
        print(str(error), file=sys.stderr)
        return EXIT_TRANSPORT
    except (ValueError, OSError) as error:
        print(f"Usage error: {error}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
