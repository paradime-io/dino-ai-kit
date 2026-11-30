# Administration API for DinoAI

Sources: https://docs.paradime.io/developers/graphql-api/admin-api/dinoai and https://docs.paradime.io/developers/graphql-api/admin-api/conventions.

Every operation here is one file in `references/graphql/`, copied from the docs, run as:

```bash
python3 "$KIT/scripts/paradime_api.py" graphql \
  --query-file "$SKILL/references/graphql/<Name>.graphql" \
  --variables '<JSON>'
```

`$SKILL` is this skill's folder. For long input, write the JSON to a file and pass `--variables-file`. With an account API key, the workspace is `PARADIME_WORKSPACE_UID` or `--workspace <uid>` after `graphql`.

## Requirements, as documented

- **Plan**: the DinoAI operations (agent definitions, agent graph, sync from code, DinoAI settings, consumption budgets) and reading jobs are available on every plan. Environments and integrations (`ListEnvironments.graphql`, `AgentIntegrations.graphql`) are part of the Enterprise plan: on other plans they fail with `PLAN_UPGRADE_REQUIRED`.
- **Key**: an account API key with the `X-Paradime-Workspace` header (the kit script sends it), or a workspace API key. The `platform` and `workspaceUid` budget targets need an account API key.
- **Capability group**: **DinoAI admin**, which grants `dinoai:admin:read`, `dinoai:admin:write` and `budgets:write`. `paradime_api.py check` lists the key's capabilities. Reading an agent's `environment` also needs **Environment admin**; reading a budget's `user` also needs **User access admin** or **User access viewer**; `ListEnvironments` needs **Environment admin**; `AgentIntegrations` needs **Integrations admin**.
- A key keeps the capabilities it was created with. To add a group, the user creates a new key in **Settings > API Keys** and revokes the old one.
- Running agents is a different group, **DinoAI agent API**. An admin-only key cannot trigger a run.
- The docs describe a `paradime.admin` SDK client (`paradime.admin.dinoai`, `paradime.admin.jobs`) and a `paradime admin` CLI. `paradime-io` 6.12.0 does not contain them. Use GraphQL through the kit script, and the SDK or CLI admin client only where the installed `paradime-io` version has it. The SDK admin client has no methods for consumption budgets.

## Consent

Each mutation below changes the workspace and is written to its audit log with the API key as the actor. Before running one, show the user the operation name, the target workspace and the exact JSON input, and wait for a yes. Reads (`Agents`, `Budgets`, `SyncJob`, `ListEnvironments`) need no approval. `AgentIntegrations` is a read, but selecting `installUrl` makes a new connect link that lets anyone who opens it connect an account for 30 minutes: show that link only to the person who should connect the integration, and never write it to a file.

## Operations

| File | Operation | Kind | Notes |
| - | - | - | - |
| `Agents.graphql` | `workspace.dinoAiAgentDefinitions` | read | Lists agents ordered by slug. `source` is `YAML` or `UI`. |
| `CreateAgent.graphql` | `createDinoAiAgentDefinition` | mutation | Creates a workspace agent. |
| `UpdateAgent.graphql` | `updateDinoAiAgentDefinition` | mutation | Replaces name, spec and Slack bot fields. |
| `DeleteAgent.graphql` | `deleteDinoAiAgentDefinition` | mutation | Deletes by slug. |
| `SetGraph.graphql` | `setDinoAiAgentGraph` | mutation | Replaces every delegation in the workspace. |
| `SyncAgents.graphql` | `syncDinoAiAgentDefinitionsFromCode` | mutation | Imports `.dinoai/agents/` as a job. |
| `SyncJob.graphql` | `adminJob` | read | Follows the sync job. |
| `DinoAiSettings.graphql` | `setDinoAiWorkspaceSettings` | mutation | Workspace DinoAI settings. |
| `Budgets.graphql` | `consumptionBudgets` | read | Lists budgets. |
| `SetAgentBudget.graphql` | `setConsumptionBudget` | mutation | Creates or replaces one target's budget. |
| `DeleteAgentBudget.graphql` | `deleteConsumptionBudget` | mutation | Removes a budget: the target is unlimited again. |
| `ListEnvironments.graphql` | `workspace.environments` | read, Enterprise | Variables `{"type": "AGENT"}` list Agent environment slugs. |
| `AgentIntegrations.graphql` | `workspace.agentIntegrations` | read, Enterprise | Which agent integrations are connected. |

The docs show no standalone read for one agent by slug or for `dinoAiSettings`, so this skill ships none. Read agents with `Agents.graphql`. `first` is fixed at 50 in that file; for more, check `totalCount` and see Pagination below.

## Create an agent

Variables for `CreateAgent.graphql`, as in the docs:

```json
{
  "input": {
    "slug": "freshness-triage",
    "name": "Freshness triage",
    "spec": {
      "role": "Data reliability engineer",
      "goal": "Find out why a source is stale and propose a fix.",
      "backstory": "You support the analytics team. Check source freshness and the recent Bolt runs before you answer.",
      "slack": { "channel": "#data-alerts", "answerIn": "THREAD", "updates": "FINAL" },
      "gitWrites": { "comment": true }
    }
  }
}
```

- `spec.role`, `spec.goal` and `spec.backstory` are required.
- Always send your own `slug`: with a slug, the same input again returns the agent unchanged, and a slug held by an agent with other settings is `CONFLICT`. Without a slug Paradime mints one on every call, so a retry creates a second agent.
- A field left out of `spec` is unset on the agent. The documented spec fields:
  - `model`: a model tier, `HAIKU`, `SONNET` or `OPUS`. `modelFamily`: a family slug your account offers. Left out, the agent runs on the defaults.
  - `fallback: NONE`: no fallback model answers. Left out, fallbacks are on.
  - `environment`: slug of the Agent environment. Left out, the default.
  - `tools` and `mcpTools`: a mode, `ALLOWLIST` or `DENYLIST`, and the tool names. The docs page shows no JSON example of this object. The SDK page names its fields `mode` and `names`. Confirm the shape on https://docs.paradime.io/graphql-reference/mutations/createDinoAiAgentDefinition before sending it, and do not guess.
  - `slack` (`channel`, `answerIn`: `THREAD` or `CHANNEL`, `updates`: `ALL` or `FINAL`), `msTeams`, `jira.defaultWatchers`.
  - `gitWrites`: `comment`, `edit`, `approve`, `merge`. Through the API each is `false` by default, which differs from the YAML defaults. Send the ones the agent needs.
- Outside `spec`: `slackBotName` and `slackBotIconUrl` (must be `https://`).
- Delegates are not part of `spec`. Use `SetGraph.graphql`.
- The result's `source` is `UI`: an API-created agent is a workspace agent.

## Update or delete

- `UpdateAgent.graphql` variables: `{"input": {"slug": ..., "name": ..., "spec": {...}}}`. It replaces the whole definition: every field you leave out is cleared, including `slackBotName` and `slackBotIconUrl`. Read the agent first, change what the user asked for, and send the full definition back. `Agents.graphql` selects only a few fields, so if you do not hold the agent's full spec (from the create input or the user), stop and ask rather than send a partial one.
- Delegates are kept on update. A slug no agent holds is `NOT_FOUND`.
- `DeleteAgent.graphql` variables: `{"input": {"slug": "freshness-triage"}}`. Deleting again is not an error and the slug is free to reuse. An agent that another agent delegates to cannot be deleted: remove it from the graph first.
- Create, update and delete refuse an agent imported from `.dinoai/agents/` with `CONFLICT`. Change its YAML file and sync instead.

## Set the agent graph

Variables for `SetGraph.graphql`:

```json
{
  "input": {
    "edges": [
      { "fromSlug": "pipeline-lead", "toSlug": "freshness-triage" },
      { "fromSlug": "pipeline-lead", "toSlug": "model-reviewer" }
    ]
  }
}
```

- This replaces every delegation between the workspace's agents, not one agent's. An agent in no edge delegates to nobody. Read the current graph with `Agents.graphql` (`agentsSquad`), add or remove the edges the user asked for, and send the complete list. Show the user the edges that will disappear as well as the ones added.
- A cycle is refused.
- Agents imported from YAML keep the delegates their file lists in `agents_squad`. An edge from such an agent that its file does not list is `CONFLICT`.
- The docs example reads back one agent with the slug `pipeline-lead` written into the document. Edit that slug in `SetGraph.graphql` to the parent you are setting, or read the result with `Agents.graphql` afterwards.

## Sync agent definitions from code

`SyncAgents.graphql` variables: `{"input": {"branch": "main"}}`. Leave `branch` out to read the repository's default branch.

- It imports the files under `.dinoai/agents/` by slug: creates agents, replaces those with the same slug, and never deletes one. A file replaces an agent with the same slug even when that agent was authored in the app or through the API. Tell the user which existing workspace agents share a slug with a file before running it.
- It returns a job. Poll `SyncJob.graphql` with `{"jobId": "<job id>"}` every few seconds until `status` is `SUCCEEDED` or `FAILED`. `QUEUED` and `RUNNING` both mean not finished.
- Only the API key that started the job can read it, in the same workspace. Another key gets `NOT_FOUND`.
- Result: `added`, `updated`, `skipped` (files skipped as invalid: a non-zero count means a YAML file needs fixing), `branch`, `commitSha`, `isFetched` (`false` when Paradime could not fetch the repository and read the commits it already had, so the newest commit may be missing).
- Failures: a workspace with no git repository is `CONFLICT`. A branch the repository does not have fails the job with `VALIDATION_FAILED`. A sync that does not finish within 10 minutes fails with `INTERNAL`.

## DinoAI workspace settings

`DinoAiSettings.graphql` variables: `{"input": {"sqlQueryToolEnabled": true}}`. `sqlQueryToolEnabled` is the DinoAI warehouse access switch: whether DinoAI may run SQL queries against the warehouse. It is the only setting the docs show. A setting left out keeps its value, and `null` is refused. Turning it off stops every agent's SQL tools in the workspace, so say that when asking for approval.

## Consumption budgets

A budget caps the DinoAI credits one target may spend in a calendar month. `SetAgentBudget.graphql` variables:

```json
{ "input": { "target": { "agentSlug": "freshness-triage" }, "monthlyAllowance": 2000000 } }
```

Set exactly one field of `target`:

| `target` field | Scope | Rule |
| - | - | - |
| `platform: true` | `PLATFORM`, the whole account | An account key granted every active workspace of the account |
| `workspaceUid` | `WORKSPACE` | An account key granted that workspace |
| `userUid` | `USER`, one person in the targeted workspace | The person is, or was, a member |
| `allAgents: true` | `ALL_AGENTS`, every agent of the targeted workspace together | |
| `agentSlug` | `AGENT`, one agent of the targeted workspace | The agent need not be defined yet |

- `monthlyAllowance` is a number of credits, from 0 (no spend at all) to 9223372036854775807. The app shows millions: a 2M budget in the app is `2000000` here. Repeat the number back to the user in both forms before sending.
- An agent's use counts against its `AGENT` budget, then `ALL_AGENTS`, the workspace's and the account's. A target with no budget is unlimited.
- `Budgets.graphql` variables: `{"scopes": ["WORKSPACE", "AGENT"]}`. An empty `scopes` list returns no budgets. The `PLATFORM` budget is listed only for an account key granted every active workspace.
- `DeleteAgentBudget.graphql` variables: `{"input": {"target": {"agentSlug": "freshness-triage"}}}`. The target becomes unlimited, which raises what it can spend: say so.

## Errors

Errors are in the top-level `errors` array (the kit script prints them and exits 4). Branch on `extensions.code`, not the message. `extensions.field` is the path to the bad input field.

| Code | Meaning here |
| - | - |
| `UNAUTHENTICATED` | Key missing, invalid, expired or revoked. |
| `MISSING_CAPABILITY` | The key lacks **DinoAI admin**, or was not granted this workspace, or a `platform` or `workspaceUid` budget was sent from a key that may not set it. |
| `WORKSPACE_REQUIRED` | Account key without a workspace. Set `PARADIME_WORKSPACE_UID` or pass `--workspace`. |
| `NOT_FOUND` | No agent has the slug you update. No member has the `userUid`. The key cannot reach the `workspaceUid`. A job read by another key. |
| `VALIDATION_FAILED` | Blank name or spec field, invalid or reserved slug, unavailable `modelFamily`, `slackBotIconUrl` not `https://`, a graph cycle, more or fewer than one budget `target` field, negative `monthlyAllowance`, a `null` setting. |
| `CONFLICT` | The agent comes from `.dinoai/agents/`. The slug belongs to an agent with other settings. Another agent delegates to the one being deleted. A graph edge starts at a YAML agent whose file does not list it. Sync in a workspace with no git repository. |
| `PLAN_UPGRADE_REQUIRED` | The plan does not include the operation (environments, integrations). |
| `RATE_LIMITED` | HTTP 429. Wait `retryAfter` seconds and send the same request again. Paradime did not run it. |
| `INTERNAL` | Unexpected error. The message holds a reference ID for support. |

A field the key cannot read returns `null` with its own error while the rest of the query returns data, so check `errors` even when `data` has values.

## Limits

- Rate limits per key, sliding 60 seconds: 1,200 queries and 300 mutations. Job polls count as reads.
- Query limits: depth 15, 30 aliases, 500 fields, fragment nesting 15.
- Introspection is disabled (`__schema` and `__type` fail). Field and type details are on https://docs.paradime.io/graphql-reference.
- Pagination: lists are connections taking `first` (default 100, maximum 500) and `after` (the previous page's `pageInfo.endCursor`), with `totalCount`.
- Writes are safe to send again: `create` with the same input returns the existing object, `update` and `set` change nothing, `delete` succeeds. A write that changes nothing adds no audit entry.
