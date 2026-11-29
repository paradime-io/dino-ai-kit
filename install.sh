#!/usr/bin/env bash
#
# Paradime DinoAI Kit installer (macOS, Linux, Git Bash on Windows)
#
# Checks what the kit needs and adds the plugin to the coding agents you name.
# It never asks for, reads or stores a Paradime API key.
#
#   bash install.sh                 check prerequisites and print next steps
#   bash install.sh --check         report status only, change nothing
#   bash install.sh --with-claude   add the plugin to Claude Code
#   bash install.sh --with-claude --mcp-url URL
#                                   ...and set the Paradime MCP server URL
#   bash install.sh --with-codex    add the kit's marketplace to OpenAI Codex
#   bash install.sh --with-cli      install the Paradime CLI (pip install paradime-io)
#   bash install.sh --help

set -euo pipefail

REPO="paradime-io/dino-ai-kit"
MARKETPLACE="paradime"
PLUGIN="paradime"
DOCS="https://github.com/${REPO}#readme"

CHECK_ONLY=0 WITH_CLAUDE=0 WITH_CODEX=0 WITH_CLI=0

MCP_URL=""

usage() { sed -n '3,15p' "$0" | sed 's/^# \{0,1\}//'; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --check) CHECK_ONLY=1 ;;
    --with-claude) WITH_CLAUDE=1 ;;
    --with-codex) WITH_CODEX=1 ;;
    --with-cli) WITH_CLI=1 ;;
    --mcp-url)
      [[ $# -ge 2 ]] || { echo "--mcp-url needs a URL" >&2; exit 64; }
      MCP_URL="$2"; shift ;;
    --mcp-url=*) MCP_URL="${1#--mcp-url=}" ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 64 ;;
  esac
  shift
done

# The URL is per company: https://mcp-<region>.paradime.io/company/<company-token>/mcp
if [[ -n "$MCP_URL" && ! "$MCP_URL" =~ ^https://[A-Za-z0-9.-]+\.paradime\.io/ ]]; then
  echo "--mcp-url must be your Paradime MCP server URL from Settings > MCP Access (https://...paradime.io/...)" >&2
  exit 64
fi

ok()   { printf '  [ok]   %s\n' "$*"; }
warn() { printf '  [warn] %s\n' "$*"; }
fail() { printf '  [fail] %s\n' "$*" >&2; }
step() { printf '\n%s\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }

PYTHON=""
find_python() {
  local candidate
  for candidate in python3 python python3.13 python3.12 python3.11; do
    if have "$candidate" && "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
      PYTHON="$candidate"
      return 0
    fi
  done
  return 1
}

FAILED=0

step "Prerequisites"
if find_python; then
  ok "Python $("$PYTHON" -c 'import platform; print(platform.python_version())') ($PYTHON)"
else
  fail "Python 3.11 or later is required for the kit's scripts and hooks."
  FAILED=1
fi
if have git; then ok "git"; else warn "git not found (needed to install from this repository)"; fi

step "Paradime connection"
if [[ -n "${PARADIME_API_ENDPOINT:-}" && -n "${PARADIME_API_SECRET:-}" ]]; then
  ok "API credentials found in the environment"
elif [[ -f "$HOME/.paradime/credentials" ]]; then
  ok "API credentials found in ~/.paradime/credentials"
else
  warn "No Paradime API credentials found. This is fine if you use the Paradime MCP server."
  echo "         To add them, ask your agent to run the paradime-connect skill, or see $DOCS"
fi
if have paradime; then
  ok "Paradime CLI installed"
elif [[ $WITH_CLI -eq 1 && $CHECK_ONLY -eq 0 ]]; then
  if [[ -n "$PYTHON" ]] && "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'; then
    "$PYTHON" -m pip install --upgrade paradime-io && ok "Paradime CLI installed" || { fail "pip install paradime-io failed"; FAILED=1; }
  else
    fail "The Paradime CLI needs Python 3.11 or later."
    FAILED=1
  fi
else
  warn "Paradime CLI not installed (optional; --with-cli installs it)"
fi

step "Coding agents"
if have claude; then
  if [[ $WITH_CLAUDE -eq 1 && $CHECK_ONLY -eq 0 ]]; then
    claude plugin marketplace add "$REPO" || true
    CONFIG=()
    if [[ -n "$MCP_URL" ]]; then CONFIG=(--config "mcp_url=$MCP_URL"); fi
    if claude plugin install "${PLUGIN}@${MARKETPLACE}" "${CONFIG[@]+"${CONFIG[@]}"}"; then
      ok "Claude Code: plugin installed"
      if [[ -n "$MCP_URL" ]]; then
        echo "         Paradime MCP server added. In Claude Code run /mcp and authenticate plugin:${PLUGIN}:paradime."
      else
        echo "         To add the Paradime MCP server: /plugin configure ${PLUGIN}@${MARKETPLACE} in Claude Code."
      fi
    else
      fail "Claude Code: plugin install failed"; FAILED=1
    fi
  else
    ok "Claude Code found (--with-claude adds the plugin)"
  fi
elif [[ $WITH_CLAUDE -eq 1 ]]; then
  fail "Claude Code CLI not found. Install it from https://claude.com/claude-code and run this again."
  FAILED=1
fi
if have codex; then
  if [[ $WITH_CODEX -eq 1 && $CHECK_ONLY -eq 0 ]]; then
    if codex plugin marketplace add "$REPO"; then
      ok "Codex: marketplace added. Open /plugins in Codex and install Paradime DinoAI."
    else
      fail "Codex: could not add the marketplace"; FAILED=1
    fi
  else
    ok "Codex found (--with-codex adds the kit's marketplace)"
  fi
elif [[ $WITH_CODEX -eq 1 ]]; then
  fail "Codex CLI not found. Install it and run this again."
  FAILED=1
fi

step "Next"
echo "  Cursor and Grok: see the install steps in $DOCS"
echo "  Then ask your agent: \"Connect to Paradime\" or \"What is the state of our data pipelines?\""
exit "$FAILED"
