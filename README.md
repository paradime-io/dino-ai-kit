# Paradime DinoAI Kit

Skills and a plugin that make your AI coding agent do data work through [Paradime](https://www.paradime.io). One plugin for **Claude Code**, **OpenAI Codex**, **Cursor** and **Grok**: it notices when a request is about data and handles it with Paradime's warehouse connection, dbt metadata, Bolt orchestration and DinoAI agents, under your Paradime permissions. The agent never holds a warehouse password.

[![License](https://img.shields.io/badge/License-Apache%202.0-blue)](LICENSE)
[![Skills](https://img.shields.io/badge/Skills-Paradime%20Skills%20License-6f42c1)](LICENSE-SKILLS.md)
[![Plugin](https://img.shields.io/badge/Plugin-v0.1.0-green)](plugins/dino-ai)
[![Python](https://img.shields.io/badge/Python-3.11%2B-yellow)](https://python.org)

## What it does

### Agents that do the analysis and deliver it

Your coding agent designs, deploys, tests and schedules DinoAI agents that then run on their own inside Paradime, with the warehouse, the dbt project, Bolt and Slack at hand (`dinoai-agents`):

| Ask for | What runs, and where the result lands |
| - | - |
| "Every Monday, go through last week's product metrics and tell #product-metrics what moved and why" | A weekly digest in Slack: what moved, the segment behind each move, what to distrust this week, a chart for the biggest move |
| "Let people ask data questions by mentioning @Paradime in Slack" | An analyst in Slack that answers in the thread with the number, a table or chart, and the SQL it ran; follow-ups keep context |
| "After the nightly build, check revenue and signups and tell us only if something looks off" | An anomaly investigator that says data problem or business change, with the evidence |
| "Every morning, check the data is fresh before people use it" | A freshness and load watcher that posts only when a table is late, with the run behind it |
| "Before each renewal, put a usage summary on the HubSpot account" | A usage note on every company renewing in 30 days, and one line in Slack |
| "When a Bolt run fails, find the cause and post it in #data-oncall" | A triage agent on the failed run, or a healer that opens the fix pull request |

The agent examples follow Paradime's own guides and Agent app templates; [`dinoai-agents`](plugins/dino-ai/skills/dinoai-agents/references/use-cases.md) lists them all.

### Data work in your coding session

| Ask for | Skill |
| - | - |
| "Load our Stripe and HubSpot data into Snowflake every morning, before dbt runs" | `dlt-ingestion-pipeline`: a dlt pipeline in the dbt repository, credentials in Paradime, scheduled in Bolt |
| "Build a React dashboard for these metrics" | `claude-dashboard`: a dashboard inside Claude whose charts query the warehouse through the Paradime connector each time it is opened |
| "Run dbt build every night at 2am" / "Why did last night's run fail? Fix it." / "What is the state of our pipelines?" | `bolt-create-pipeline`, `bolt-fix-pipeline`, `bolt-pipeline-status` |
| "How many orders did we take last week?" / "What breaks if I drop this column?" | `sql-query`, `warehouse-metadata`, `discovery-metadata`, `lineage-dependencies` |
| "Chart revenue by month" / "Build a Streamlit or React app for this" | `data-visualization`, `streamlit-app`, `react-data-app` |
| "Create a Paradime workspace for the marketing team" / "Connect Claude to Paradime" | `paradime-create-workspace`, `paradime-connect` |

Anything else about data goes to `paradime-router`, which picks the backend and the skill. Requests that have nothing to do with data ("fix the bug in auth.py") are left to your agent as before.

## Install

### Claude Code

```bash
claude plugin marketplace add paradime-io/dino-ai-kit
claude plugin install paradime@paradime --config mcp_url=<your-mcp-server-url>
```

The plugin brings the Paradime MCP server with it. Your server URL is in Paradime under **Settings → MCP Access**. Leave `--config` out to set it later with `/plugin configure paradime@paradime`; installing from `/plugin` inside Claude Code asks for it. Then run `/mcp` and authenticate `plugin:paradime:paradime`.

### OpenAI Codex

```bash
codex plugin marketplace add paradime-io/dino-ai-kit
```

Then open `/plugins` in Codex and install **Paradime DinoAI** from the Paradime DinoAI Kit marketplace. Codex has no way for a plugin to ask for your MCP server URL, so add the Paradime MCP server to Codex yourself, or use an API key ([Connect to Paradime](#connect-to-paradime)).

### Cursor

Add this repository as a team marketplace under **Dashboard → Plugins & MCPs**, then install **Paradime DinoAI**. The plugin adds the skills, an always-on rule that routes data work to them, a session hook, and the Paradime MCP server. A team admin sets the server URL once, as `PARADIME_MCP_URL` under **Plugins → Configure**; each user then authenticates it under **Settings → MCP**.

### Grok

```bash
grok plugin install paradime --trust
```

or pick it in the `/marketplace` tab. The plugin brings the Paradime MCP server, which reads its URL from the `PARADIME_MCP_URL` environment variable: set it in your shell profile before starting Grok. Grok also loads Claude Code plugins that are already installed on the machine.

### Installer

`bash install.sh` (macOS, Linux) or `.\install.ps1` (Windows) checks the prerequisites and can add the plugin for you.

| Flag | Does |
| - | - |
| `--check` / `-Check` | Report status, change nothing |
| `--with-claude` / `-WithClaude` | Add the plugin to Claude Code |
| `--mcp-url <url>` / `-McpUrl <url>` | With `--with-claude`, set the Paradime MCP server URL in the same step |
| `--with-codex` / `-WithCodex` | Add the kit's marketplace to Codex |
| `--with-cli` / `-WithCli` | Install the Paradime CLI (`pip install paradime-io`, Python 3.11+) |

## Connect to Paradime

The kit needs one of these. Ask your agent to "connect to Paradime" and the `paradime-connect` skill walks you through it. No workspace yet? Ask it to "create a Paradime workspace" (`paradime-create-workspace`).

For dashboards inside Claude (`claude-dashboard`), also add Paradime to Claude as a connector: in Claude, **Settings → Connectors → Add custom connector**, with the same MCP server URL. A published dashboard calls claude.ai connectors only, not the MCP server the plugin adds to Claude Code.

**Paradime MCP server** (sign in with your browser). The plugin declares it in Claude Code, Cursor and Grok, and only needs your server URL from **Settings → MCP Access** in Paradime (see [Install](#install) for where each host takes it). In Codex and other clients, add it as a remote MCP server: [Paradime MCP server docs](https://docs.paradime.io/products/dino-ai/mcp-server). If you added `paradime` to Claude Code by hand before, remove that entry (`claude mcp remove paradime`) so the tools are not listed twice.

**Paradime API key** (for creating pipelines and agents, and for clients without remote MCP). Generate an account API key under **Settings → API Keys**, then:

```bash
export PARADIME_API_ENDPOINT="<endpoint shown with the key>"
export PARADIME_API_SECRET="prdm_cmp_..."
export PARADIME_WORKSPACE_UID="<workspace uid>"
```

or run `paradime login`. See [API keys](https://docs.paradime.io/developers/api-keys) for the capabilities to grant.

## How it works

```text
You -> Claude Code / Codex / Cursor / Grok
         -> the kit sees a data request and loads the matching skill
              -> Paradime MCP server (OAuth, acts as you)           -> warehouse, catalog, lineage, Bolt
              -> or Paradime GraphQL API (API key, kit scripts)     -> Bolt, Discovery, Administration
              -> or a DinoAI agent running inside your workspace    -> SQL, warehouse metadata, repository
```

1. **Detecting data requests.** In Claude Code and Codex a hook reads each prompt, matches it against patterns (no network call, no model call, a few milliseconds) and, for a data request, tells the agent which skill to use. In Cursor an always-on rule does the same job. In Grok, and in a Codex install from the OpenAI directory, which does not allow hooks, the skill descriptions carry it. Set `DINO_AI_ROUTING=off` to turn the hook off.
2. **Going through Paradime.** Each skill uses the Paradime MCP tools when the session has them, and otherwise the kit's scripts with your API key. The scripts are Python standard library only.
3. **Many warehouses, one path.** Paradime connects to Snowflake, BigQuery, Databricks, Redshift, Trino, ClickHouse, SQL Server, Microsoft Fabric, DuckDB and more. The skills find out which one the workspace uses and read its metadata through Paradime.
4. **Controls.** SQL passes a guard first: one statement, read-only unless you approve the exact statement, and a row limit (default 100, at most Paradime's cap of 1,000). Anything that triggers a run, changes a schedule, deploys an agent or spends credits is shown to you before it runs.

Charts and apps are built on saved query results (`queries/*.sql`, `data/*.csv`, `data/manifest.json`), not on a live warehouse connection, so nothing the kit generates contains a credential.

See [`plugins/dino-ai/`](plugins/dino-ai/) for the plugin's own documentation and [SECURITY.md](SECURITY.md) for the security model.

## Requirements

- Python 3.11 or later on `PATH` for the kit's scripts and hooks. On Windows, [Git for Windows](https://git-scm.com/download/win) as well: hooks run in Git Bash.
- A Paradime account, and either the MCP server connected or an API key.
- Optional: the Paradime CLI and SDK (`pip install paradime-io`, Python 3.11 or later).

## Troubleshooting

| Problem | Fix |
| - | - |
| The agent answers a data question without Paradime | Check the plugin is enabled. Name the skill, for example `/paradime:sql-query`, or say "use Paradime". |
| `Missing PARADIME_API_ENDPOINT and PARADIME_API_SECRET` | Set the variables in your shell profile or run `paradime login`, then restart the agent. |
| `HTTP 401` or `HTTP 403` | The key is wrong, expired or lacks a capability. `python3 plugins/dino-ai/scripts/paradime_api.py check` lists what it can do. |
| MCP tools return nothing | The workspace has no warehouse or repository connected, or the dbt project has not been parsed in Paradime yet. |
| SQL through the API route does nothing | A workspace admin enables the SQL Execution Tool under **Settings → DinoAI**, and the key needs the "DinoAI agent API" capability. |
| Claude Code: `plugin:paradime:paradime` shows "URL is unset or invalid" | The plugin's URL option is empty. `/plugin configure paradime@paradime`, then restart. With an API key only, you can ignore it. |
| The hook routes prompts you did not want routed | `DINO_AI_ROUTING=off`. |

## Contributing

```bash
bash tests/run-tests.sh --verbose      # macOS, Linux
.\tests\run-tests.ps1 -Verbose         # Windows
claude plugin validate ./plugins/dino-ai --strict
```

The tests use the standard library only, call no network and need no Paradime account. CI runs them on Linux, macOS and Windows. [AGENTS.md](AGENTS.md) describes the layout and the rules; [docs/publishing.md](docs/publishing.md) covers releasing to the plugin directories.

## License

Copyright © 2026 Paradime Labs, Inc.

The skills (everything under a plugin's `skills/` directory) are licensed under the [Paradime Skills License](LICENSE-SKILLS.md). Everything else in this repository is licensed under [Apache 2.0](LICENSE).
