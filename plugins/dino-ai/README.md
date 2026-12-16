# Paradime DinoAI plugin

Build DinoAI agents that do your data work on their own and deliver the result where your team already is: a weekly metrics digest in Slack, an analyst that answers `@Paradime` questions in the thread, an investigator that explains a metric that moved, a watchdog for late data, renewal notes in HubSpot. Your coding agent designs, deploys, tests and schedules them in [Paradime](https://www.paradime.io).

The same plugin routes everyday data work through Paradime: SQL with a read-only guard and row limits, warehouse and dbt metadata, lineage, Bolt pipelines, dlt ingestion pipelines, dashboards, and Streamlit and React data apps. Works in Claude Code, OpenAI Codex, Cursor and Grok.

The plugin holds no warehouse credentials and asks for none. It reaches your data through the Paradime MCP server (you sign in with your browser) or the Paradime API (an API key you create), with the permissions Paradime gives that user or key.

## Install

In Claude Code:

```
/plugin install paradime-io --marketplace paradime-io/dino-ai-kit
```

Claude Code then asks for your **Paradime MCP server URL** (Paradime → **Settings → MCP Access**). After that, run `/mcp` and authenticate `plugin:paradime:paradime`.

Codex, Cursor and Grok: see the [repository README](https://github.com/paradime-io/dino-ai-kit#install).

## Skills

| Skill | Use it to |
| - | - |
| `paradime-router` | Pick the backend and the skill for any data request |
| `paradime-connect` | Connect the MCP server, set up an API key, fix a broken connection |
| `paradime-create-workspace` | Create a Paradime workspace and finish its setup: repository, warehouse connections, environments, users |
| `sql-query` | Run a SQL query with controls and limits |
| `warehouse-metadata` | List databases, schemas, tables and columns in the connected warehouse |
| `discovery-metadata` | Query dbt metadata: models, tests, sources, ownership, freshness, run results |
| `lineage-dependencies` | Trace upstream and downstream dependencies and assess the impact of a change |
| `bolt-pipeline-status` | See the current state of data pipelines |
| `bolt-create-pipeline` | Create a Bolt pipeline |
| `bolt-fix-pipeline` | Diagnose, fix and retry a failed pipeline |
| `claude-dashboard` | Build a dashboard inside Claude whose charts query Paradime each time it is opened |
| `data-visualization` | Build charts and dashboards from SQL queries, as one HTML file |
| `streamlit-app` | Create a Streamlit app from data |
| `react-data-app` | Create a React app from data |
| `dinoai-agents` | Build, deploy and schedule DinoAI agents that analyse data and deliver it: a Slack digest, an analyst in Slack, a metric alert, renewal notes |
| `dlt-ingestion-pipeline` | Build a dlt pipeline that loads an API, database, files or SaaS tool into the warehouse, scheduled in Bolt |

In Claude Code a skill can be called by name, for example `/paradime:bolt-pipeline-status`. Usually you just ask, and the plugin picks.

## Setup

Ask your agent to **connect to Paradime**, or do it by hand:

- **MCP server**: the plugin declares it, named `paradime`. It needs your company's URL from **Settings → MCP Access** in Paradime:

  | Host | Where the URL goes |
  | - | - |
  | Claude Code | `/plugin configure paradime@paradime`, or `--config mcp_url=<url>` on `claude plugin install`; then `/mcp` → **Authenticate** |
  | Cursor | `PARADIME_MCP_URL`, set by a team admin under **Dashboard → Plugins → Configure** |
  | Grok | the `PARADIME_MCP_URL` environment variable |
  | Codex | not bundled: add a remote MCP server named `paradime` in Codex's own MCP configuration |

  Leave it empty if you use only an API key.
- **API key**: generate an account API key under **Settings → API Keys**, then set `PARADIME_API_ENDPOINT`, `PARADIME_API_SECRET` and `PARADIME_WORKSPACE_UID`, or run `paradime login`.

Check an API key with:

```bash
python3 scripts/paradime_api.py check
```

Requirements: Python 3.11 or later. On Windows, Git Bash for the hooks.

## What is in the plugin

```text
.claude-plugin/ .codex-plugin/ .cursor-plugin/ .grok-plugin/   one manifest per host
skills/                     the sixteen skills
hooks/prompt-hooks.json     Claude Code and Codex: session and prompt hooks
hooks/cursor-hooks.json     Cursor: session hook
rules/                      Cursor: always-on routing rule
mcp/                        the Paradime MCP server, one file per host (Claude Code, Cursor, Grok)
scripts/
  run_python.sh             finds Python 3 and runs a script
  paradime_api.py           GraphQL client for the Paradime API
  dino_agent.py             runs a DinoAI agent and waits for its answer
  sql_guard.py              checks a SQL statement and applies a row limit
  dataset.py                saves query results as files that charts and apps read
  router/                   the hooks: prompt classification and session context
```

## The hooks

| Host | Hook | What it does |
| - | - | - |
| Claude Code, Codex | `SessionStart` | Tells the agent the kit is installed, where it is, and whether API credentials are configured |
| Claude Code, Codex | `UserPromptSubmit` | Matches the prompt against patterns for data work and, on a match, names the skill to use |
| Cursor | `sessionStart` | The same session context. Cursor's prompt hook cannot add context, so an always-on rule does the routing |
| Grok | none | The skill descriptions do the routing |

The hooks read the prompt text, environment variable names and whether `~/.paradime/credentials` exists. They make no network call, never read or print a key's value, never block a prompt, and exit 0 on any error. Turn them off with `DINO_AI_ROUTING=off`.

## Controls

- **SQL**: every statement goes through `scripts/sql_guard.py`. One statement per call. Read-only unless you approve the exact statement. A row limit is added (default 100) and can never exceed Paradime's cap of 1,000 rows. `DINO_SQL_DEFAULT_LIMIT` and `DINO_SQL_MAX_LIMIT` lower the limits.
- **Changes**: triggering or cancelling a run, creating or changing a schedule, deploying an agent, and anything that spends DinoAI credits is shown to you first.
- **API keys**: sent only over HTTPS to hosts under `paradime.io` (set `PARADIME_ALLOW_CUSTOM_ENDPOINT=1` for a private deployment), and never printed.
- **Generated apps and dashboards**: read saved result files. They contain no credentials and make no warehouse connection.

The guard is a safety net in front of your warehouse's own permissions, not a replacement for them: give the Paradime connection used by agents a role that can only do what you want agents to do.

## Privacy

The plugin sends nothing to Paradime or anyone else on its own. Network calls happen only when a skill runs a request for you, and go only to your Paradime API endpoint or MCP server. It has no telemetry. Paradime's handling of your data is described in its [privacy policy](https://www.paradime.io/privacy-policy); your AI agent's provider has its own.

## Support

[Paradime support](https://docs.paradime.io/get-help/support) · [Developer docs](https://docs.paradime.io/developers) · [Issues](https://github.com/paradime-io/dino-ai-kit/issues)

## License

Copyright © 2026 Paradime Labs, Inc.

The skills in `skills/` are licensed under the [Paradime Skills License](LICENSE-SKILLS.md). The rest of the plugin (manifests, hooks, scripts) is licensed under [Apache 2.0](LICENSE).
