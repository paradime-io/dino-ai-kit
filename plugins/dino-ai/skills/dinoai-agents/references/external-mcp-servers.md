# External MCP servers for agents

Source: https://docs.paradime.io/products/dino-ai/programmable-agents/external-mcp-servers.

An agent can call tools from MCP servers outside Paradime, next to its built-in tools. This is a different thing from the Paradime MCP server that a coding assistant connects to: here Paradime is the client.

## Connecting a server is done by a person in the app

There is no API or YAML for adding a server. Tell the user the steps:

1. **Settings > Integrations**, under the DinoAI agent integrations, **MCP Servers**, **Add MCP Server**.
2. **Server URL**: Paradime connects over MCP's Streamable HTTP transport, to `https://` addresses on the public internet only. **Display name** is optional and also names the server's tools.
3. **Authentication**: **Public (no auth)**, or **OAuth 2.1**. Leave **Client ID (optional)** empty to register Paradime automatically.
4. **Connect**, or **Connect & Authorize** and approve in the window that opens. The server shows as **Connected** and its page lists its tools.

Servers that only accept clients registered in advance (the docs name Looker and Xero): register an OAuth client on the server first as a public client that uses PKCE, with the redirect URI `https://<your Paradime host>/mcp-client/callback` (for example `https://app.paradime.io/mcp-client/callback`), then enter its client ID in the dialog. The dialog has no field for a client secret.

## Tool names

`mcp__<server>__<tool>`. The server part is the display name in lowercase with anything other than letters and digits replaced by `_`: a server named "My GitHub" gives `mcp__my_github__<tool>`. `mcp__<server>__*` matches every tool of one server.

Names are at most 64 characters: a longer server part is cut to 40 characters and a longer tool part is cut to fit. Take the exact names from the server's page in the app or from the agent builder's tool picker, which already shows the shortened names. Do not guess a tool name.

## Which MCP tools an agent gets

Three layers, each of which can only narrow the one before:

| Layer | Where | Default |
| - | - | - |
| Server | The server's page in **Settings > Integrations**: a toggle per tool | Every tool on |
| Agent environment | **Settings > Environments**, under **Agent**: the environment's **MCP tools** list | Every connected server, every tool |
| Agent | `tools` in the YAML, or the builder's **Tools** section | Every tool the server and environment allow |

In the agent YAML, list MCP tools with the other tools:

```yaml
tools:
  mode: allowlist
  list:
    - run_sql_query
    - mcp__looker__*
```

- An allowlist refuses any tool it does not name, MCP tools included. An agent with an allowlist and no `mcp__` entry gets no MCP tools.
- Without a `tools` block, or with a denylist that does not name them, the agent gets every MCP tool its server and environment allow.
- Prefer single tool names over `mcp__<server>__*` when the server has tools that write.
- The deprecated `mcpTools` block still limits an agent that has one, on top of `tools`. Add the MCP tools the agent needs to `tools` before removing it, because removing it can give the agent MCP tools the block refused.

## Keeping a connection working

- Paradime refreshes a server's OAuth tokens before each agent run.
- If access is revoked on the server's side, the connection shows an error and its tools are left out of agent runs until it is reconnected. An agent that suddenly stops using an MCP tool: check the server's status in **Settings > Integrations > MCP Servers**.
- **Reconnect** removes and re-adds the server and resets its tool settings in the Agent environments. For a server added with your own client ID, do not use **Reconnect**: remove it and add it again with that client ID.

## Built-in agent integrations are separate

Jira, Linear, Notion, Google Drive, Slack and the like are **Agent** integrations under **Workspace Settings > Integrations**, connected by a person signing in. Their tools are the built-in ids in [tools.md](tools.md), not `mcp__` names. To read which are connected through the API, see [admin-api.md](admin-api.md).
