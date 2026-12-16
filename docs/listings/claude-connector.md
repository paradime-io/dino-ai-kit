# Claude: Paradime MCP connector

Portal: https://claude.ai/directory/manage → **Submit new** → **MCP connector**. Docs: https://claude.com/docs/connectors/building/submission.

## Before submitting

**Tool annotations.** The directory requires a `title` and a `readOnlyHint` or `destructiveHint` on every tool. They are added in `paradime-backend` on the branch `eng-6427-mcp-tool-annotations` ([PR #5731](https://github.com/paradime-io/paradime-backend/pull/5731)), which has to be deployed before the portal's Tools step syncs the tools:

- Every tool sends a `title` (top level and in `annotations`): the DinoAI tool registry's display name, or, for the warehouse metadata tools that have none, one built from the tool name ("List tables in a Snowflake schema").
- Every tool sends `readOnlyHint`. Eight tools write: `rename_file`, `run_sql_query`, `trigger_bolt_schedule_run`, `trigger_bolt_schedule_run_with_overrides`, `trigger_dinoai_agent_session` and `send_dinoai_agent_session_message` with `destructiveHint: true`; `create_pull_request` and `switch_workspace` with `destructiveHint: false`.
- Reads that need approval in Paradime (Jira, Linear, Notion, Google Drive and HubSpot reads, pull request reads, DuckDB listings) are now read-only. Before the change they were labelled destructive, because the hints followed the approval setting.

## 1. Connection

- **Users connect to different URLs** → **URL pattern**:

  ```
  ^https://mcp-[a-z0-9-]+\.paradime\.io/company/[^/]+/mcp$
  ```

  Each user pastes their URL from Paradime **Settings → MCP Access**. The host part is lowercase, as Claude requires.
- A URL-pattern listing is published only once it has the **Verified** label; its review takes longer.

## 2. Tools

Synced from the server. Check the annotation table above shows through, and that no tool is flagged.

## 3. Listing

| Field | Value |
| - | - |
| Server name (max 100) | `Paradime` |
| One-liner (max 200) | Query your warehouse, explore dbt models and lineage, run Bolt pipelines and start DinoAI agents, with your own Paradime permissions. |
| Categories (1 to 5) | From the portal's list: data and analytics, developer tools |
| Documentation URL | https://docs.paradime.io/products/dino-ai/mcp-server |
| Privacy policy URL | https://www.paradime.io/privacy-policy |
| Support contact | support@paradime.io |
| Icon | [assets/paradime-icon-512.png](assets/paradime-icon-512.png) (512 × 512, transparent) |
| Slug (permanent) | `paradime` |

**Description** (max 2,000):

> Paradime is the platform data teams use to build, run and govern dbt projects. This connector gives Claude your Paradime workspace: your warehouse, your dbt project, its lineage, your Bolt pipelines and your DinoAI agents.
>
> Ask Claude to answer a question from the warehouse, find the right dbt model and its owner, trace what a column change would break, see which pipelines failed overnight and why, trigger a Bolt run, read a pull request, or start a DinoAI agent and follow its session.
>
> Every call runs as you. You sign in to Paradime in the browser and approve the connection; Claude gets exactly your Paradime role and workspace permissions, and every tool call is logged against your user, like your own queries and Bolt runs. Admins see and revoke connected clients in Settings → MCP Access, and can allow, deny or require approval per tool.
>
> SQL works on Snowflake, BigQuery, Databricks and Redshift, and warehouse metadata on those plus Trino, SQL Server, ClickHouse, DuckDB and Microsoft Fabric. When your workspace connects them, Claude can also read Jira, Linear, Confluence, Notion, Google Drive and HubSpot. One connection covers every Paradime workspace you can access.

## 4. Use cases

- **Primary use cases:** answer data questions from the warehouse; explore dbt models, sources, owners and lineage; check and trigger Bolt pipelines and read failure summaries; read the dbt repository and open pull requests; start and follow DinoAI agent sessions.
- **What users need first:** a Paradime account (paid plan; business and read-only seats are free), a workspace with a warehouse and a git repository connected, and the dbt project parsed at least once. The MCP URL comes from **Settings → MCP Access**.
- **Reads or writes:** both. Writes are opening pull requests, renaming files, triggering Bolt runs, starting agent sessions, and SQL the user's role allows.

## 5. Company

| Field | Value |
| - | - |
| Company name | Paradime Labs, Inc. |
| Website | https://www.paradime.io |
| Primary contact | The person who submits, with a paradime.io email |

## 6. Authentication

- **Authentication requirement:** Required.
- **Method:** OAuth with Dynamic Client Registration (`oauth_dcr`). The server advertises `registration_endpoint` (`/company/<token>/mcp/register`), PKCE with `S256`, public clients (`token_endpoint_auth_methods_supported: ["none"]`), and metadata at the path-inserted and path-appended `.well-known` locations. It does not advertise CIMD.
- Anthropic-held client credentials cannot be used with a URL pattern; leave that empty.

## 7. Data handling

- **API:** Paradime's own (first party).
- **Personal health data:** no. **Sponsored content:** no.

## 8. Test & launch

Add the server as a custom connector in Claude (**Settings → Connectors → Add custom connector**, name `Paradime`, your company's URL), sign in, and call every tool once from a conversation. For Verified review, a reviewer asks by email for a test account: prepare a dedicated Paradime user on a demo workspace with sample data, a connected warehouse and repository, at least one Bolt schedule and one deployed agent, and no MFA.

## 9. Compliance

Read and accept the seven acknowledgements (directory guidelines, first-party API usage, financial transactions, AI media generation, prompt injection, conversation data collection, public documentation).

## After submitting

Status and reviewer feedback appear in the portal. Pair the connector with the plugin listing once both are submitted from the same organization. Escalations: `mcp-review@anthropic.com`.
