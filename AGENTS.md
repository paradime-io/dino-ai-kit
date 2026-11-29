# Agent guidelines: dino-ai-kit

## What this repository is

The Paradime DinoAI Kit: one plugin, `plugins/dino-ai/`, that makes AI coding agents (Claude Code, OpenAI Codex, Cursor, Grok) do data work through Paradime. It ships fifteen skills, hooks that detect data requests, and standard-library Python scripts that call the Paradime GraphQL API.

## Layout

```
plugins/dino-ai/                         the plugin (published name: paradime)
  .claude-plugin/plugin.json             Claude Code manifest (hooks: prompt-hooks.json)
  .codex-plugin/plugin.json              Codex manifest, with the `interface` block the OpenAI directory needs
  .cursor-plugin/plugin.json             Cursor manifest (hooks: cursor-hooks.json, rules: rules/)
  .grok-plugin/plugin.json               Grok manifest (no hooks: Grok ignores hook output)
  hooks/prompt-hooks.json                SessionStart + UserPromptSubmit, Claude Code and Codex format
  hooks/cursor-hooks.json                sessionStart, Cursor format
  rules/paradime-data-routing.mdc        Cursor always-on rule: does the routing Cursor hooks cannot
  mcp/claude.json                        Paradime MCP server, URL from the `mcp_url` userConfig option
  mcp/cursor.json                        same, URL from the `PARADIME_MCP_URL` plugin variable
  mcp/grok.json                          same, URL from the `PARADIME_MCP_URL` environment variable
  scripts/
    run_python.sh                        finds Python 3.11+, runs a script once
    paradime_api.py                      credentials + GraphQL client (check, workspaces, graphql)
    dino_agent.py                        DinoAI agent sessions: run, send, status
    sql_guard.py                         one statement, read-only by default, row limit
    dataset.py                           query results as queries/*.sql + data/*.csv + data/manifest.json
    router/intents.py                    prompt patterns -> skill
    router/context.py                    hook output text and per-host format
    router/prompt_filter.py              UserPromptSubmit hook
    router/session_start.py              SessionStart hook
  skills/<name>/SKILL.md                 fifteen skills, each with references/ and sometimes assets/
  assets/logo.svg                        Paradime mark, used by every manifest
  LICENSE, LICENSE-SKILLS.md             copies of the root files (the plugin folder is what gets installed)
.claude-plugin/marketplace.json          Claude Code marketplace
.agents/plugins/marketplace.json         Codex marketplace
.cursor-plugin/marketplace.json          Cursor marketplace
.grok-plugin/marketplace.json            Grok marketplace
install.sh / install.ps1 / bin/install.mjs   installers
scripts/package.py                       builds the Codex directory ZIP (plugin without hooks)
tests/                                   unittest suite + run-tests.sh / run-tests.ps1
docs/publishing.md                       how to release to each plugin directory
```

## Rules

1. **Never commit credentials.** Placeholders only (`prdm_cmp_...`). `tests/test_repo.py` scans for real ones.
2. **Two licenses.** Everything under `plugins/*/skills/` is under `LICENSE-SKILLS.md`; everything else is Apache 2.0. Each `SKILL.md` carries `license: Paradime Skills License. See LICENSE-SKILLS.md`. After editing a root license file, copy it to `plugins/dino-ai/`; a test fails if they differ.
3. **Through Paradime only.** No skill or script connects to a warehouse or asks for warehouse credentials. Backends, in order: Paradime MCP tools, then the kit scripts with an API key. `paradime-create-workspace` sets up Paradime's own warehouse connections, and even there a secret goes from the user to Paradime directly (a secret-manager reference, the CLI in the user's own terminal, or the app), never through the agent.
4. **Plugin scripts are standard library only**, Python 3.11+, and never print a secret. `paradime_api.py` refuses non-HTTPS endpoints and hosts outside `paradime.io` unless `PARADIME_ALLOW_CUSTOM_ENDPOINT=1`.
5. **Hooks must be fast, offline and harmless**: no network, exit 0 on any error, `{}` when there is nothing to add.
6. **One version.** The four `plugin.json` files, the marketplace files, `package.json`, `KIT_VERSION` in `paradime_api.py`, the README badge and every skill's `metadata.version` carry the same version. Tests check the manifests and skills.
7. **Facts come from Paradime's docs** (`https://docs.paradime.io/llms.txt`) and the `paradime-io` package. Copy GraphQL documents from the docs into `references/graphql/`. Do not invent fields, flags or tool arguments.
8. **Do not copy other vendors' skills.**

## Why each host has its own files

| | Claude Code | Codex | Cursor | Grok |
| - | - | - | - | - |
| Prompt hook can add context | yes | yes | no | no |
| Session hook can add context | yes | yes | yes (`additional_context`) | no |
| Plugin root variable | `CLAUDE_PLUGIN_ROOT` | `PLUGIN_ROOT`, also sets `CLAUDE_PLUGIN_ROOT` | `CURSOR_PLUGIN_ROOT` | `GROK_PLUGIN_ROOT` |
| Hooks allowed in the public directory | yes | no | yes | yes |
| Per-user MCP server URL | `userConfig`, prompted at install | none | `variables`, set by a team admin | environment variable |

So there is no `hooks/hooks.json`, which every host would auto-load: each manifest names the hooks file written for that host, and Grok gets none. For the same reason there is no `.mcp.json` or `mcp.json` at the plugin root: each manifest's `mcpServers` points at its own file under `mcp/`, because the URL placeholder syntax differs per host, and Codex gets no server. Hook scripts find the plugin root from their own path, not from a variable. Where there is no prompt hook, routing depends on the skill descriptions, so keep the patterns in `router/intents.py`, the Cursor rule and the descriptions naming the same intents.

## Adding or changing a skill

- Directory name = `name` in frontmatter, lowercase with hyphens. Frontmatter keys: `name`, `description`, `license`, `metadata` (`author`, `version`).
- The description says what the skill does, when to use it, in the words a user would use, and what it is not for. Under 1,024 characters, no angle brackets, no `: ` or ` #` in an unquoted value.
- Body in workflow order. Detail goes in `references/`, linked from `SKILL.md`. Templates go in `assets/`.
- Changes to anything outside the session need the user's consent, shown exactly as they will be sent.
- Add the skill to `EXPECTED_SKILLS` in `tests/test_repo.py`, to the table in `paradime-router`, to the Cursor rule, to `router/intents.py`, and to both READMEs.

## Testing

```bash
bash tests/run-tests.sh --verbose          # macOS, Linux
.\tests\run-tests.ps1 -Verbose             # Windows
claude plugin validate ./plugins/dino-ai --strict --profile directory
python scripts/package.py codex            # the OpenAI directory ZIP
```

| File | Covers |
| - | - |
| `test_sql_guard.py` | read-only classification, single statement, quoting differences between warehouses, limits |
| `test_paradime_api.py` | credential resolution, auth headers, endpoint allow-list, errors, no secret in output |
| `test_dino_agent.py` | waiting for an agent turn: stale status, expired, stopped, timeout |
| `test_dataset.py` | dataset files, manifest, type inference, names, agent reply parsing |
| `test_router.py` | prompt routing, hook output per host, hooks run as subprocesses |
| `test_repo.py` | manifests agree, skills are well formed, links and GraphQL files, licenses, directory rules, no credentials |

No test calls the network or needs a Paradime account.
