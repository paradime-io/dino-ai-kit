# Run an agent and follow the run

Sources: the DinoAI Programmable Agents API page, the Python SDK module page, the DinoAI CLI page, and `paradime-io` 6.12.0.

Requirements: a workspace with DinoAI programmable agents enabled, and an API key with the **DinoAI agent API** capability (the CLI page also says the Paradime DinoAI plan). Starting a run or sending a message spends DinoAI credits and may use warehouse compute, so show the user the exact command first.

## The four clients

| Client | Use when |
| - | - |
| Kit script `dino_agent.py` | Default. Python 3.11+, no install, waits for the answer, JSON output. |
| `paradime dinoai` CLI | A person wants an interactive chat in a terminal, or a Bolt command. |
| Python SDK `paradime.dinoai_agents` | The trigger lives in Python code: Airflow, Lambda, a CI script. |
| Raw GraphQL | Routing to a Slack thread from the kit, or any other HTTP client. |

## Kit script

```bash
python3 "$KIT/scripts/dino_agent.py" run --agent NAME --message "TASK"
python3 "$KIT/scripts/dino_agent.py" run --agent NAME --message "TASK" --base-branch BRANCH_OR_SHA --model-family SLUG
python3 "$KIT/scripts/dino_agent.py" run --agent NAME --message "TASK" --no-wait
python3 "$KIT/scripts/dino_agent.py" send --session ID --message "FOLLOW-UP"
python3 "$KIT/scripts/dino_agent.py" status --session ID
python3 "$KIT/scripts/dino_agent.py" status --session ID --steps [--after N] [--include-tool-io] [--max-chars N]
```

- `run` needs `--agent`, `--message` or both. Without `--agent` the run uses the ad-hoc agent.
- `run` and `send` wait for the turn: `--timeout` seconds (default 900), `--poll-interval` seconds (default 5). `--no-wait` returns as soon as the run is queued.
- `--workspace UID` goes before the subcommand: `dino_agent.py --workspace UID run ...`.
- Output is one JSON object: `agent_session_id`, `status`, `timed_out`, `messages`, `child_session_ids`, `workspace_uid`, `warning` when Paradime adjusted the request, and with `--steps`, `steps` and `startup_steps`. `run` also prints `DinoAI session <id>` to stderr before waiting, so an interrupted wait can be resumed.
- Exit codes: 0 completed, 2 credentials, 3 transport or HTTP, 4 GraphQL error, 5 the run failed, expired or was stopped, 6 still running at the timeout, 64 bad usage. On 6 the run continues in Paradime: check it with `status`.
- The script has no Slack thread option. Use GraphQL for that (below).

## `paradime dinoai` CLI

Install with `pip install paradime-io` (Python 3.11+). Flags, all optional:

| Flag | Short | Meaning |
| - | - | - |
| `--agent` | `-a` | Named agent. Omit for an ad-hoc agent. |
| `--message` | `-m` | Opening message. When given, runs a single turn and exits. |
| `--session` | `-s` | Resume an existing session by id. The history is replayed first. |
| `--model-family` | | Family slug for a new session. Cannot be combined with `--session`. An unknown slug runs on the default family with a warning. |

```bash
paradime dinoai --agent data-quality-checker                                   # interactive chat
paradime dinoai --agent data-quality-checker --message "Which models have no tests?"
echo "Summarize today's failed dbt runs" | paradime dinoai --agent data-quality-checker
paradime dinoai --session xwzdneft6emspe0f                                     # rejoin
paradime dinoai --session xwzdneft6emspe0f --message "Now generate the missing YAML files"
paradime dinoai --agent analyst --model-family fast --message "Revenue by month?"
```

- With piped stdin and no `--message`, the message is read from stdin and one turn runs.
- A one-shot turn exits non-zero when the run ends `FAILED`, `EXPIRED` or `STOPPED` (6.12.0 source), so scripts and Bolt can detect failure.
- Ctrl-C aborts only the local view. The run continues server-side and the CLI prints the `--session` command to rejoin.
- From 6.8.0 each finished tool call prints as one line (tool outputs are not printed), and the spinner shows the start-up step while the pod boots. The spinner also shows `WAITING`: the previous turn already returned `COMPLETED` and the backend is still moving to your follow-up.
- The CLI has no flags for base branch or Slack routing. Use the kit script, SDK or GraphQL for those.
- An interactive chat needs a terminal a person is typing in. As a coding agent, use the one-shot forms.

## Python SDK

`from paradime import Paradime`, then `Paradime(api_endpoint=..., api_secret=..., workspace_uid=...)` for an account API key (needs `paradime-io` 6.0.0 or later), reading the three values from environment variables, never literals in the file.

| Method | Arguments | Returns |
| - | - | - |
| `dinoai_agents.trigger_run` | `agent`, `message`, `slack_channel`, `slack_thread`, `base_branch`, `model_family` (all keyword, all optional, at least one of `agent` or `message`) | `DinoaiAgentTriggerResult`: `ok`, `agent_session_id`, `status` (`"queued"`), `warning` |
| `dinoai_agents.trigger_run_and_wait` | the same, plus `timeout` (default 3600) and `poll_interval` (default 10) | `DinoaiAgentRun` |
| `dinoai_agents.send_message` | `agent_session_id`, `message` | `DinoaiAgentTriggerResult` |
| `dinoai_agents.get_run` | `agent_session_id`, `include_steps`, `include_tool_io`, `steps_after`, `max_chars` | `DinoaiAgentRun`: `ok`, `status`, `messages`, `child_session_ids`, `workspace_uid`, `steps`, `startup_steps` |

- `trigger_run` raises `ValueError` when neither `agent` nor `message` is set, or when only one of `slack_channel` and `slack_thread` is.
- `trigger_run_and_wait` raises `DinoaiAgentRunFailedException` (`paradime.apis.dinoai_agents.exception`) on a failed run, and `TimeoutError` at the timeout. In 6.12.0 the exception is raised for `FAILED`, `STOPPED` and `EXPIRED`; the docs page names only `FAILED`.
- `model_family` is a parameter in 6.12.0. One docs page still says the SDK does not wrap it: on an older installed version, use GraphQL.
- `include_steps` was added in 6.8.0. A backend without the fields rejects the query with a `ParadimeAPIException`.
- `DinoaiAgentRunStatus` (`paradime.apis.dinoai_agents.types`): `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `EXPIRED`, `STOPPED`, and `UNKNOWN` for a status the installed SDK does not know, treated as not finished.

## Raw GraphQL

Three operations, in `references/graphql/`:

```bash
python3 "$KIT/scripts/paradime_api.py" graphql \
  --query-file "$SKILL/references/graphql/TriggerDinoaiAgentRun.graphql" \
  --variables '{"agent": "data-quality-checker", "message": "Check stg_orders for missing not_null tests."}'

python3 "$KIT/scripts/paradime_api.py" graphql \
  --query-file "$SKILL/references/graphql/DinoaiAgentRun.graphql" --variables '{"id": "<agentSessionId>"}'

python3 "$KIT/scripts/paradime_api.py" graphql \
  --query-file "$SKILL/references/graphql/SendDinoaiAgentMessage.graphql" \
  --variables '{"agentSessionId": "<id>", "message": "Now also check stg_customers."}'
```

`triggerDinoaiAgentRun` arguments:

| Argument | Meaning |
| - | - |
| `agent` | Name of the agent (the file name under `.dinoai/agents/` without `.yml`), or a slug. |
| `message` | Prompt appended to the agent's context. With only `agent`, the run starts from role, goal and backstory. |
| `slack` | `{"channel": "C0123456789", "threadTs": "1714142436.001200"}`: the Slack channel ID and the thread timestamp to reply in. Both subfields are required when `slack` is given. |
| `baseBranch` | Git branch, tag or commit the run starts from. Defaults to the repository's default branch. |
| `modelFamily` | Family slug for this run, overriding the agent's. An unrecognized slug does not fail the run: it starts on the default family and the response carries `warning`. |

At least one of `agent` or `message` is required. The response has `ok`, `agentSessionId`, `status` (always `"queued"` on accept) and `warning`.

From any other HTTP client, POST the same document to the API endpoint with `Content-Type: application/json` and either `Authorization: Bearer <account key>` plus `X-Paradime-Workspace: <workspace uid>`, or `X-API-KEY` and `X-API-SECRET` for a legacy workspace key. Read the key from the environment.

## Statuses

| Status | Meaning | Terminal |
| - | - | - |
| `QUEUED` | Accepted, waiting for an agent pod. `startupSteps` shows the checklist (`Spinning up environment`, `Cloning repository`, `Checking out branch`). | No |
| `RUNNING` | The agent is working. | No |
| `COMPLETED` | The agent finished the turn. | Yes |
| `FAILED` | The run did not complete. The last message usually holds the error. | Yes |
| `EXPIRED` | The agent pod never started. No message will come. | Yes |
| `STOPPED` | The run was stopped before it finished, for example with **Stop** in the app. Modelled by the SDK and the kit script; the GraphQL page lists only the five above. | Yes |

A session that finished an earlier turn keeps reporting that turn's terminal status until the new turn starts. After `send`, count `COMPLETED` or `FAILED` only once a message that was not there before has arrived. The kit script and the CLI handle this; a hand-written poll loop must too.

## Messages, steps, start-up steps, child sessions

- `messages`: what the agent delivered, each with `ts` (Unix seconds), `role` (`agent`) and `content`.
- `steps`: every step so far as the session panel shows them. Each has `index`, `role` (`USER`, `AGENT`, `TOOL`), `toolName` for a `TOOL` step, `content`, `truncated`. Arguments: `after` (only steps with a greater `index`: pass the last one you read), `includeToolIo` (default false: adds `toolInput` and tool output, which can hold raw query results and file contents), `maxChars` (default 2000, at most 20000). Null with an error when the steps cannot be read.
- `startupSteps`: `label` and `done` per item, empty when the run has no checklist.
- `childSessionIds`: sessions of agents started with `invoke_agent`. Read each with the same query.
- `steps` and `startupSteps` are read only when selected. `DinoaiAgentRun.graphql` selects both; `dino_agent.py status` selects them only with `--steps`.
- Ask for tool input and output only when needed, and do not paste raw query results into a file or a chat the user did not ask for.

## Follow-ups and session lifetime

- The agent pod stays alive up to 24 hours after the last message. Within that window a follow-up resumes the same conversation with full context.
- The agent works through one message at a time. A message sent while it is busy is queued and picked up when the current turn finishes.
- Every session can be continued, whatever started it (chat, Bolt, Slack, Teams, API), from the reply box in the app or with `sendDinoaiAgentMessage`.
- Use a follow-up to refine a result or ask what a run did. Start a new run for a new task: long threads cost more credits.

## Base branch and model family

- `baseBranch` / `--base-branch` / `base_branch`: the branch, tag or commit SHA the agent checks out before creating its working branch. Pass the pull request's head branch or exact commit to make the agent work on that change. It does not change which agent definition is used: YAML agents are always read from the default branch.
- `modelFamily` / `--model-family` / `model_family`: applies to the new session only. Check the returned `warning`: an unknown slug silently becomes the default family otherwise.

## Route output to a Slack thread

- Standing channel for every run: `slack.channel` in the agent YAML.
- One run into one existing thread: the `slack` argument (GraphQL) or `slack_channel` plus `slack_thread` (SDK). `channel` is the Slack channel ID such as `C0123456789`, and `threadTs` is the thread's timestamp such as `1714142436.001200`. Both are required together. Omit both to leave routing to the agent's YAML.
- The Paradime bot must be in the channel.
