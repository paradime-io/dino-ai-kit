# Operate agents: sessions, credits, budgets, failures

## Find and read sessions

Every run is a session, whatever started it: chat, Bolt, Slack, a pull request, or the API.

- **Paradime MCP server**: it exposes four agent-session capabilities: list recent sessions in the workspace, get a session's status and message transcript, trigger a new session, and send a follow-up message. The docs page names the capabilities, not the tool names or arguments. Look in this session's tool list for Paradime tools whose names contain `dinoai_agent_session` (for example `list_dinoai_agent_sessions`, `get_dinoai_agent_session`, `trigger_dinoai_agent_session`, `send_dinoai_agent_session_message`) and follow each tool's own input schema. Trigger and send need the user's approval; list and get do not.
- **API**: there is no documented operation that lists sessions. With a session id, `python3 "$KIT/scripts/dino_agent.py" status --session ID --steps` reads it. Keep the session id every `run` prints.
- **App**: the DinoAI Agent app lists recent sessions under **Recents**. **View all** adds a search box that matches titles and session ids, filters for **Status**, **Type** (chat, Bolt, Slack, API) and **Agent**, and a sortable **Started** column. Each session has its own shareable URL. The session page shows status, session id, source, start time, credits consumed, and while running, runtime and burn rate, with a **Stop** button.
- There is no documented API operation to stop a run. To stop one, the user presses **Stop** on the session page. A stopped session stays in the list as stopped.

## Credits

- DinoAI credits are consumed by tokens processed, tool usage and operation complexity. Long conversations with large context cost more over time.
- Each model bills at its own rate, so the model family is the main cost lever for an agent. See the cost tiers in [yaml-reference.md](yaml-reference.md).
- Credit Saver Mode is automatic: when a conversation gets long, DinoAI summarizes it and continues from the summary.
- What an agent spent: the **credits** pill on the session page, and **Settings > Budget & Consumption > DinoAI Credits**, **Workspace** tab, **Monthly credits by agent** (last 6 months).
- To keep a recurring agent cheap, the docs' advice is: keep threads focused on one task, start a new session for a new task, and give a specific, detailed prompt so the first try is right.

## Budgets

A budget is a monthly allowance of credits. Budgets are tracked per calendar month and reset on the 1st.

- In the app (admins only): **Settings > Budget & Consumption > DinoAI Credits**. Platform admins set each workspace's allowance on the **Platform** tab. Workspace admins allocate it across users on the **Workspace** tab (shared pool, or per-user where exhausting a share pauses only that user's agents), and the **Agents** section applies one combined cap for background agents plus optional per-agent caps, entered in millions of credits.
- Copilot is never capped. Budgets and caps apply to background agents.
- Through the API: `Budgets.graphql`, `SetAgentBudget.graphql`, `DeleteAgentBudget.graphql`, with the **DinoAI admin** capability group. See [admin-api.md](admin-api.md). An agent's use counts against its `AGENT` budget, then `ALL_AGENTS`, the workspace's and the account's.
- For a new unattended agent, propose a per-agent budget alongside the deploy. Setting, changing or deleting one needs the user's approval of the exact target and number.
- When an agent that used to run stops running near the end of a month, read the budgets for its slug, `ALL_AGENTS` and the workspace before looking elsewhere.

## A run fails or misbehaves

Read the run first: `dino_agent.py status --session ID --steps`. Add `--include-tool-io` only when the step names are not enough, because tool output can hold raw query results.

| What you see | Check |
| - | - |
| The trigger is rejected before a session starts | `paradime_api.py check`: the key needs the **DinoAI agent API** capability, and an account key needs a workspace UID. The workspace needs DinoAI programmable agents enabled. HTTP 401 or 403 from the script means the key or its capabilities. |
| "Agent could not be found" | [naming-and-slugs.md](naming-and-slugs.md): reference matches, agent is on the default branch or deployed in the workspace, no two agents share the name, `name:` equals the file name. |
| `EXPIRED` | The agent pod never started, so there are no messages. Read `startup_steps` to see how far start-up got, then trigger the run again. If it expires repeatedly, check the workspace's git repository connection and Agent environment in the app, and contact Paradime support with the session id. |
| `FAILED` at start-up | An `environment` slug that cannot be resolved fails the session at startup. Compare the YAML's `environment` with the Agent environment slugs. Also look at `startup_steps` for the step that did not finish (cloning, checking out `baseBranch`). |
| `FAILED` mid-run | The last message and the last steps. Common causes visible there: a tool the allow-list refuses, an integration that is not connected, a SQL query over the tool's time limit (5 minutes; on Snowflake the query is stopped after 15), a model that failed with `fallback: none` set. |
| `STOPPED` | Someone stopped it in the app. |
| The run completes but did nothing useful | It is unattended and made an assumption: the final message says which. Tighten the goal or the task. |
| The agent says a tool was refused | The id is not in the allow-list, or it is explicit-allowlist-only (Bolt trigger and retry tools, Slack thread tools), or `git_writes` forbids the pull request write, or an `allowlist` does not name the `mcp__` tool. |
| SQL tools do nothing | The workspace's DinoAI warehouse access switch (`sqlQueryToolEnabled`) may be off, or the Agent environment has no warehouse connection. |
| An MCP server's tools are missing | The server's connection shows an error until reconnected. See [external-mcp-servers.md](external-mcp-servers.md). |
| Nothing appears in Slack | The Slack integration is not connected, or the Paradime bot is not in the channel (`/invite @Paradime`). With `updates: final` only the last message posts. |
| A different model ran than expected | An unknown `model_family` falls back to the default family. Check the trigger's `warning` and the session header, which names the family used. |
| The kit script exits 6 | The wait timed out and the run is still going. Check it later with `status`. Raise `--timeout` for long tasks. |
| A Bolt-triggered agent run fails after an hour | The Bolt command waits at most 1 hour. Narrow the task or split it across schedules. |
| A Bolt trigger is refused with "already has 5 runs in progress" | Five runs of an agent-only schedule are in progress. Wait for one to finish. |
| A follow-up gets no answer | The session's pod lives 24 hours after the last message. After that, start a new run. A message sent while the agent is busy is queued until the current turn finishes. |
| An edit to the YAML has no effect | The change is on a feature branch, not the default branch. Or a workspace copy with the same reference exists and wins over the repository. Or a run in flight keeps the model family and environment it started with. |
| A custom reviewer posts nothing | With no `dinoai-findings` block in its final message the check is neutral. If `reviewed_head` does not match the pull request head, Paradime withholds the findings. A skipped review posts nothing by design. |

## Changing a deployed agent

- YAML agent: edit the file, open a pull request, merge to the default branch. The Administration API refuses to update or delete it.
- Workspace agent: the agent builder, or `UpdateAgent.graphql` with the full definition.
- Re-run the test plan in SKILL.md after any change to tools, `git_writes`, environment or model family.
- Retiring an agent: remove it from every Bolt schedule, reviewer and `agents_squad` first, then delete the file (YAML) or the definition (workspace). A sync from code never deletes an agent, so a workspace copy of a removed YAML agent has to be deleted separately; confirm with `Agents.graphql`.
