"""What the hooks tell the host agent, and how each host wants it formatted."""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts"))

import paradime_api  # noqa: E402  (needs the path above)

PLUGIN_NAME = "paradime-dino-ai"
ROUTING_ENV = "DINO_AI_ROUTING"

BACKEND_RULE = (
    "Go through Paradime: use Paradime MCP tools if this session has them, otherwise the kit "
    "scripts. Do not connect to the warehouse directly, and do not ask for warehouse credentials."
)


def routing_enabled(env: Optional[Mapping[str, str]] = None) -> bool:
    env = os.environ if env is None else env
    return env.get(ROUTING_ENV, "on").strip().lower() not in ("off", "0", "false", "no")


def api_status(env: Optional[Mapping[str, str]] = None, home: Optional[Path] = None) -> str:
    """Say whether API credentials are configured, from local state only."""
    try:
        credentials = paradime_api.load_credentials(env=env, home=home)
    except paradime_api.CredentialsError:
        return "not configured"
    return f"configured ({credentials.key_type} key from {credentials.source})"


def routing_context(skill: str, summary: str) -> str:
    return (
        f"Paradime DinoAI Kit: this looks like {summary}. Use the `{PLUGIN_NAME}:{skill}` skill "
        f"(`{skill}` where skills are not namespaced). {BACKEND_RULE}\n"
        f"DinoAI Kit root: {KIT_ROOT}"
    )


# Claude Code hands each plugin option to hooks as CLAUDE_PLUGIN_OPTION_<KEY>.
MCP_URL_OPTIONS = ("CLAUDE_PLUGIN_OPTION_PARADIME_MCP_URL", "CLAUDE_PLUGIN_OPTION_paradime_mcp_url")


def mcp_status(env: Optional[Mapping[str, str]] = None) -> Optional[str]:
    """Describe the bundled MCP server's URL option, or None when the host does not pass it."""
    env = os.environ if env is None else env
    present = [name for name in MCP_URL_OPTIONS if name in env]
    if not present:
        return None
    if any(env[name].strip() for name in present):
        return "Bundled Paradime MCP server: URL set. If its tools are missing, the user signs in with /mcp."
    return (
        "Bundled Paradime MCP server: no URL set. The user can add it with "
        f"/plugin configure {PLUGIN_NAME}, or work with an API key only."
    )


def session_context(env: Optional[Mapping[str, str]] = None, home: Optional[Path] = None) -> str:
    cli = "installed" if shutil.which("paradime") else "not installed (optional)"
    mcp = mcp_status(env)
    return (
        "Paradime DinoAI Kit is installed. Data work (SQL queries, warehouse metadata, dbt "
        "metadata and lineage, Bolt pipelines, charts and dashboards, Streamlit and React data "
        f"apps, DinoAI agents) is handled by the `{PLUGIN_NAME}` skills. {BACKEND_RULE}\n"
        f"DinoAI Kit root: {KIT_ROOT}\n"
        f"Paradime API credentials: {api_status(env, home)}. Paradime CLI: {cli}.\n"
        + (f"{mcp}\n" if mcp else "")
        + "If there are no Paradime MCP tools and the API credentials are not configured, "
        "use the `paradime-setup` skill before any data work."
    )


def render(event: str, text: str, host: str) -> str:
    """Format added context for a host. An empty object means: add nothing."""
    if not text:
        return "{}"
    payload: Dict[str, Any]
    if host == "cursor":
        payload = {"additional_context": text}
    else:
        payload = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}
    return json.dumps(payload)
