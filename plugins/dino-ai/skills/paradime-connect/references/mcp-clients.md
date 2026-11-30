# Paradime MCP server: client details

Read this when a user needs to remove or revoke a connection, is still on a legacy token, or has a connected server that misbehaves.

## Where the URL comes from

**Settings → MCP Access** in Paradime (`https://app.paradime.io/settings/mcp-access`). The URL is specific to the Paradime instance:

```
https://mcp-<region>.paradime.io/company/<company-token>/mcp
```

The same page lists every client connected to the user's account, with a **Disconnect** button for each. Disconnecting takes effect at once: the client fails on its next call until the user signs in again.

## Per client

| Client | Add | Verify | Remove |
| - | - | - | - |
| Claude Code | `claude mcp add paradime --transport http <url>`, then `/mcp` → **paradime** → **Authenticate** | `claude mcp list` shows `paradime` connected | `claude mcp remove paradime` |
| Cursor | `"paradime": { "url": "<url>" }` under `mcpServers` in `~/.cursor/mcp.json`, restart, authenticate in **Settings → MCP** | A green dot beside Paradime in **Settings → MCP** | Delete the entry |
| Any other client | A remote MCP server with the URL; OAuth by default; transport HTTP/SSE | Ask the agent to list Bolt schedules through Paradime | The client's own MCP settings |

Claude Code keeps MCP credentials in `~/.claude.json`. Paradime's docs also cover Claude Desktop and claude.ai, GitHub Copilot, OpenCode, Kiro and Amazon Quick: `https://docs.paradime.io/products/dino-ai/mcp-server`.

## Access and audit

- A connected client has exactly the permissions of the Paradime user who signed in. A read-only user's client can read and not write. A role that cannot override a Bolt schedule's commands or branch is not offered `trigger_bolt_schedule_run_with_overrides` at all.
- Every tool call is logged against the user's account in Paradime. Runs started through MCP are labelled **MCP: Trigger Bolt run** or **MCP: Trigger Bolt run with overrides** in Bolt.
- When the user's Paradime account is deactivated, their MCP connections and tokens stop working.
- An admin can set which tools are allowed, denied or need permission on the MCP configure page in Paradime.

## Legacy tokens

Before OAuth, clients connected with a generated token. New tokens cannot be generated. An existing one keeps working as a bearer header until it expires or is deleted on the **Legacy tokens** tab of **Settings → MCP Access**:

```
Authorization: Bearer <legacy token>
```

It carries the user's full Paradime permissions, so it is handled like a password: kept out of repositories, shared documents and this conversation. In Claude Code, the user exports it in their own shell and passes it by variable, so it stays out of shell history:

```bash
claude mcp add paradime --transport http <url> --header "Authorization: Bearer $PARADIME_PAT"
```

For a new setup, use the browser sign-in instead.

## Troubleshooting

| Symptom | What to check |
| - | - |
| Authentication failed, 401 | Is the client still listed in **Settings → MCP Access**? Reauthenticate from the client. For a legacy token, check it still exists and has not expired. |
| Connection failed, or the sign-in never opens | The URL (re-copy it), a network or VPN blocking outbound HTTPS to `*.paradime.io`, a blocked pop-up, or a client that only supports local stdio servers. |
| Connected, but results are empty | The workspace is missing the integration behind the tool: warehouse, repository, or a parsed dbt project. |
| Tools not found | Restart the client. Remove and re-add the server if it was recently reconnected. |
| Wrong workspace | `switch_workspace`. |
| Slow, with many tool calls | Ask a specific question, and for catalog questions use `search_catalog` over `ripgrep_search` on a large repository. |
