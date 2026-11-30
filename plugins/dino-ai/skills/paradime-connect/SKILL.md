---
name: paradime-connect
description: Connects an AI coding agent to an existing Paradime account and fixes a connection that stopped working. Use when the user asks to connect, install, configure or log in to Paradime or the DinoAI Kit, when a data request cannot run because there are no Paradime MCP tools and no working Paradime API credentials, or on errors such as 401 Unauthorized, missing PARADIME_API_ENDPOINT or PARADIME_API_SECRET, "This Account API key spans workspaces", a missing API key capability, or Paradime tools not showing up. Covers the Paradime MCP server for Claude Code, Codex, Cursor and Grok, account API keys, the paradime CLI, and choosing a workspace. Not for creating a new Paradime workspace or setting one up (paradime-create-workspace).
license: Paradime Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# Connect to Paradime

This skill connects the agent to a Paradime account the user already has. A user with no workspace yet, or a workspace with no repository or warehouse connection, needs the `paradime-create-workspace` skill first.

The kit reaches Paradime in two ways. Either one is enough to start; having both covers everything.

| | Paradime MCP server | Paradime API key |
| - | - | - |
| What it is | A remote server that gives the agent Paradime tools | A token the kit's scripts send to Paradime's GraphQL API |
| Sign-in | The user signs in to Paradime in the browser (OAuth) | An admin generates a key in Paradime settings |
| Acts as | The signed-in user, with their role | The key, with the capabilities it was given |
| Good for | SQL queries, catalog search, lineage, dbt metadata, listing and triggering Bolt schedules, repository reads and pull requests | Everything in the Bolt, Discovery, DinoAI Agents and Administration APIs, including creating schedules and deploying agents |
| Needs | An MCP-capable client | Python 3.11 or later |

Recommend MCP first for someone who wants to ask questions of their data, and add an API key when they want to create pipelines or agents, or when their client cannot use remote MCP servers.

## Step 1: see what is already there

1. Look at this session's tools. Tools named `run_sql_query`, `search_catalog`, `list_bolt_schedules` or `list_workspaces` mean the MCP server is connected.
2. Check the API key. `KIT` is the kit root the session hook prints as `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above this file.

   ```bash
   python3 "$KIT/scripts/paradime_api.py" check
   ```

   It prints `ok`, the key type, where the credentials came from, the workspace, and the key's capabilities. It never prints the key.

Tell the user what you found, then do only the missing part they want.

## Step 2: connect the Paradime MCP server

The server URL belongs to the user's Paradime company, so they have to copy it: in Paradime, **Settings → MCP Access** (`https://app.paradime.io/settings/mcp-access`). It looks like `https://mcp-<region>.paradime.io/company/<company-token>/mcp`. Ask them to paste it. One URL covers every workspace they can access.

In Claude Code, Cursor and Grok the plugin already declares the server, named `paradime`; it only needs the URL. In Codex it is added by hand. Give the user the step to run: each one changes their own client configuration.

- **Claude Code**: run `/plugin configure paradime@paradime` and paste the URL into **Paradime MCP server URL** (Claude Code asks for it when the plugin is installed from `/plugin`; from the shell it is `claude plugin install paradime@paradime --config mcp_url=<url>`). Restart Claude Code, run `/mcp`, select `plugin:paradime:paradime` and choose **Authenticate**. `claude mcp list` should show it connected.
- **Cursor**: a team admin sets `PARADIME_MCP_URL` for the plugin under **Dashboard → Plugins → Configure**. Each user then authenticates the server under **Settings → MCP**.
- **Grok**: set `PARADIME_MCP_URL` in the environment Grok starts from (the shell profile), restart Grok, and complete the browser sign-in when the server is first used.
- **Codex and other clients**: add a remote (HTTP) MCP server named `paradime` with that URL using the client's own MCP configuration, and complete the browser sign-in it starts. The client has to support remote MCP servers; one that only runs local stdio servers cannot connect.

If the user added `paradime` by hand before installing the plugin, the tools now appear twice. Have them remove the manual entry (in Claude Code, `claude mcp remove paradime`). A user who works with an API key only can leave the URL empty: the bundled server then shows as not connected and nothing else is affected.

The browser asks for the organization name, then for the Paradime sign-in, then shows a consent screen naming the client. The user should approve only a screen they just triggered themselves. New tools usually appear after the client restarts or starts a new session.

Read [references/mcp-clients.md](references/mcp-clients.md) for removing or revoking a connection, legacy tokens, and why tools return nothing.

## Step 3: set up a Paradime API key

1. **Generate the key.** In Paradime, **Settings → API Keys → Generate API Key**. Only a workspace admin can, and only for workspaces they administer. If the user is not an admin, they need to ask one. Give the key a name, an expiry date, the workspaces it may reach, and only the capabilities the work needs:

   | To do this | Capability |
   | - | - |
   | See Bolt schedules and runs | Bolt schedules metadata viewer |
   | Create, trigger, cancel or delete Bolt schedules and runs | Bolt schedules admin |
   | Query dbt metadata and lineage | Discovery API Viewer |
   | Refresh the catalog | Catalog admin |
   | Run DinoAI agents, which is also how the API route runs SQL and reads warehouse metadata | DinoAI agent API |
   | List the account's workspaces | Workspace metadata viewer |

   The success screen shows the key (it starts with `prdm_cmp_`), the **API endpoint**, and each workspace's **UID**. The key is shown once.

2. **Store it where the scripts can read it, without it passing through this conversation.** Ask the user to do one of these in their own terminal. Do not ask them to paste the key to you, and do not write it to a file yourself.

   - Environment variables, in the shell profile or a secrets manager:

     ```bash
     export PARADIME_API_ENDPOINT="<endpoint shown with the key>"
     export PARADIME_API_SECRET="prdm_cmp_..."
     export PARADIME_WORKSPACE_UID="<workspace uid>"
     ```
   - Or `paradime login`, which prompts for the same values and writes `~/.paradime/credentials`. This needs the Paradime CLI: `pip install paradime-io` (Python 3.11 or later; bearer keys need version 5.13.0 or later).

   A legacy workspace API key is a key and secret pair: set `PARADIME_API_KEY` as well, and leave `PARADIME_WORKSPACE_UID` out because the key is bound to one workspace.

3. **Verify.** Run the check from step 1 again. Then, if they have more than one workspace:

   ```bash
   python3 "$KIT/scripts/paradime_api.py" workspaces
   ```

   Every kit script takes `--workspace <uid>` to target another workspace for one call.

## Step 4: confirm it works end to end

Run one read that matters to the user and show the result. With MCP, call `list_bolt_schedules` or `search_catalog`. With the API, the `bolt-pipeline-status` skill's schedule listing. Then tell them what is now possible and what would need the other backend or another capability.

## When something fails

| Symptom | Cause and fix |
| - | - |
| `Missing PARADIME_API_ENDPOINT and PARADIME_API_SECRET` | Nothing is configured in this shell. Step 3. If the user set variables in another terminal, the agent's shell does not have them: use the shell profile or `paradime login`, then restart the agent. |
| `HTTP 401` or `HTTP 403` | The key is wrong, expired or revoked, or the endpoint belongs to another region. Re-copy the endpoint that was shown with the key; generate a new key if it expired. |
| ``This Account API key spans workspaces; send the `X-Paradime-Workspace: <workspace token>` header`` | `PARADIME_WORKSPACE_UID` is not set. Set it, or pass `--workspace <uid>`. |
| The check is `ok` but an operation is refused | The key lacks that capability. Compare `capabilities` from the check with the table in step 3, and generate a key that has it. Capabilities cannot be added to an existing key from here. |
| `PARADIME_API_ENDPOINT host ... is not under paradime.io` | The kit only sends a key to `*.paradime.io`. For a private Paradime deployment the user sets `PARADIME_ALLOW_CUSTOM_ENDPOINT=1`. |
| Requests fail from some networks only | The workspace may restrict API access by IP address. An admin checks the IP restrictions in Paradime settings. |
| MCP: `401 Unauthorized` or authentication failed | The connection was disconnected or expired. Reauthenticate from the client; check **Settings → MCP Access** to see whether the client is still listed. |
| MCP is connected but tools return nothing | The underlying integration is missing: a warehouse connection for `run_sql_query`, a repository for the file tools, at least one parse of the dbt project for catalog and lineage. The data team sets these up in Paradime. |
| MCP tools do not appear | Restart the client; some cache the tool list at startup. In clients with a connector menu, make sure Paradime is enabled for the chat. |
| Claude Code: `plugin:paradime:paradime` "URL is unset or invalid" | The plugin's URL option is empty. `/plugin configure paradime@paradime`, then restart. |
| The agent used the wrong workspace | MCP: `switch_workspace`. API: `--workspace <uid>` or change `PARADIME_WORKSPACE_UID`. |
| Agent runs are refused or SQL through an agent does nothing | DinoAI programmable agents must be enabled for the workspace, the key needs the "DinoAI agent API" capability, and an admin turns on the SQL Execution Tool under **Settings → DinoAI**. |

## Optional: the routing hook

In Claude Code and Codex the kit adds a hook that notices data requests and points the agent at the right skill. It reads only the prompt text and local files, makes no network call, and can be turned off by setting `DINO_AI_ROUTING=off` in the environment.
