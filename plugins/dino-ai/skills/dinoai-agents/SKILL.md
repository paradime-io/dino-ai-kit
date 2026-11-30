---
name: dinoai-agents
description: Builds, deploys, runs and operates DinoAI Programmable Agents - named agents, as YAML in .dinoai/agents/ or in the app, that run inside the Paradime workspace with its warehouse, repository, catalog, Bolt and Slack tools. Strongest for agents that do analysis and deliver it - a weekly metrics digest in Slack, an analyst answering @Paradime questions, an anomaly investigator after the nightly build, a freshness watchdog, renewal notes in HubSpot - plus reliability and code review agents. Designs least-privilege tools, writes the YAML, deploys, tests, schedules from Bolt, CI or webhooks, and manages sessions and budgets. Use for "build an agent that...", "every Monday post what changed to Slack", "analyse X and drop it in Slack", "answer data questions in Slack", "alert us when a metric looks off", "deploy or schedule my agent". Not for a one-off question (sql-query), a dbt job (bolt-create-pipeline), a failed run (bolt-fix-pipeline), or credentials (paradime-connect).
license: Paradime Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# DinoAI Programmable Agents

A Programmable Agent is a named DinoAI agent with a fixed role, goal, backstory and set of tools. It is defined as YAML at `.dinoai/agents/<name>.yml` in the workspace's git repository, or created in the Paradime app, and it runs inside the Paradime workspace. It is triggered from the API, the Python SDK, the `paradime dinoai` CLI, a Bolt schedule, Slack, a pull request, or another agent.

This skill takes "I want an agent that does X" to a deployed, tested agent: design, build, deploy, test, schedule, operate. Most requests are one of the jobs in [references/use-cases.md](references/use-cases.md): start from the matching example. For a complete run through every step with an agent that analyses data and posts to Slack, read [references/example-data-agent.md](references/example-data-agent.md).

## When not to build an agent

- **A one-off question or task.** Run it once with the ad-hoc agent: `python3 "$KIT/scripts/dino_agent.py" run --message "..."` (no `--agent`). For a data question use the `sql-query` skill.
- **A recurring dbt job** (run, test, build on a schedule). That is a Bolt schedule: `bolt-create-pipeline`. An agent adds cost and non-determinism to something a command does exactly.
- **A fixed query on a schedule.** A Bolt schedule with a dbt or Python command.
- **A pull request review with no team-specific rules.** DinoAI Code Review's built-in reviewer needs no agent.

Build an agent when the job recurs, needs judgment over several tools (read logs, read code, query, then decide), and its scope can be written down.

## Connect to Paradime

Use the first backend this session has. Never ask for warehouse credentials: Paradime holds the connection.

1. **Paradime MCP tools** (agent-session tools to list, get, trigger and message sessions; `read_file`, `search_files_and_directories`, `ripgrep_search`, `create_pull_request`, `list_bolt_schedules`, under any server name): call them directly. They cover reading the repository, opening the deploy pull request, and running and reading sessions. They do not cover the Administration API.
2. **Paradime API**: run the kit scripts. `KIT` is the kit root the session hook prints as `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above this file. `SKILL` is this file's folder. `python3 "$KIT/scripts/paradime_api.py" check` must print `"ok": true` and list the capability the step needs: the **DinoAI agent API** group to run agents and read their output, the **DinoAI admin** group (`dinoai:admin:read`, `dinoai:admin:write`, `budgets:write`) for the Administration API.
3. Neither works: stop and use the `paradime-connect` skill.

A key keeps the capabilities it was created with. If one is missing, the user creates a new key in **Settings > API Keys** with that group. Writing the YAML and opening a pull request with local git needs neither backend.

## Consent

Show the user the exact command or input and wait for a yes before anything that changes or spends: opening or merging a pull request, every Administration API mutation (create, update, delete, graph, sync, settings, budgets), every agent run and follow-up message (credits, and warehouse compute when the agent queries), and every schedule deploy. Reads need no approval. Never print or write an API key.

## 1. Design

Infer what you can from the request and the repository, then confirm the design in one message. Ask only for what cannot be inferred: usually the Slack channel, whether the agent may change anything, and the trigger.

First read what already steers agents in the repository, so the new agent does not repeat or contradict it: existing `.dinoai/agents/*.yml`, `.dinorules`, `CLAUDE.md`, `AGENTS.md`, and skills folders.

Decide, in this order:

1. **Name**: lowercase words joined by hyphens, describing the job. It becomes the file name and what callers pass. Avoid `pr-reviewer` and `dinoai-slack-bot` unless you mean their reserved behavior. Rules: [references/naming-and-slugs.md](references/naming-and-slugs.md).
2. **Role, goal, backstory**: role is who the agent is; goal is the procedure, the output and when to stop; backstory is standing instructions and limits. The task for one run is the trigger message, not the YAML. API and Bolt runs are unattended: the agent never asks a question, it assumes and says so. Write the goal so the safe assumption is obvious.
3. **Tools**: the smallest allow-list that does the job, from [references/tools.md](references/tools.md). Without a `tools` block an agent has every tool. List the tools that write and get each one accepted by name: `run_sql_query` (executes SQL with the Agent environment's warehouse role), `write_file` and `edit_file`, `run_terminal_command` (dbt, git, gh, glab, az: this is how it commits and opens pull requests), `post_slack_message`, the Bolt trigger and retry tools, Jira, Linear, HubSpot and Confluence create and update tools, `invoke_agent`. Start read-only and add a write tool only when the user asks for the action it enables.
4. **Pull request writes**: `git_writes`. YAML defaults are comment and edit on, approve and merge off. Turn comment and edit off for a reviewer. Turn approve or merge on only at the user's explicit request.
5. **Model family**: omit to follow the workspace default. Pin a slug for a stated reason (cost: `fast`; depth: `deep`).
6. **Environment**: the Agent environment decides the warehouse connection and dbt version. Omit for the workspace default. Pin a slug when the agent must use a restricted warehouse role or another dbt version. An unknown slug fails the session at startup, so get the slug from the user or from `ListEnvironments.graphql` (Enterprise plan).
7. **Output**: a Slack channel (`thread` or `channel`, `all` or `final`), or none, in which case the answer comes back where the run was triggered.
8. **Trigger**: Bolt schedule, webhook, self-healing, Code Review, API or CI, Slack, or another agent. It decides step 5.
9. **Delegation**: only when one allow-list cannot cover the job. [references/delegation.md](references/delegation.md).

Present the design as a short table (name, what it does, tools with the writing ones marked, environment, model, output, trigger) and get a yes before writing files.

## 2. Build

Write `.dinoai/agents/<name>.yml` in the user's repository.

- Start from [assets/agent-template.yml](assets/agent-template.yml), which holds every documented key and nothing else. Field meanings, Slack output, `git_writes`, model family slugs, environments and reviewer rules: [references/yaml-reference.md](references/yaml-reference.md).
- Complete examples to adapt, most of them analysis delivered to Slack: [references/use-cases.md](references/use-cases.md) lists them with Paradime's own guides and Agent app templates. In `assets/`: `weekly-metrics-reporter.yml` (weekly digest; [references/example-data-agent.md](references/example-data-agent.md) walks it from request to schedule), `dinoai-slack-bot.yml` (an analyst answering `@Paradime` questions in Slack), `metric-anomaly-investigator.yml`, `freshness-watchdog.yml`, `renewal-prep-reporter.yml` (HubSpot notes), `bolt-failure-triager.yml`, `data-quality-checker.yml`, `dbt-pr-reviewer.yml`. More patterns: https://docs.paradime.io/guides/programmable-agents.
- `name:` must equal the file name without `.yml`, or the agent refuses to run. `version: 1`. `role`, `goal` and `backstory` are required.
- Use the warehouse metadata tool ids for the workspace's actual warehouse.
- For tools from an external MCP server (`mcp__<server>__<tool>`), the server must be connected in the app first: [references/external-mcp-servers.md](references/external-mcp-servers.md).
- Do not write keys that are not in the template. Do not write the deprecated `mcpTools` block.
- Check the file parses as YAML before showing it, for example `python3 -c "import yaml,sys; yaml.safe_load(open(sys.argv[1]))" .dinoai/agents/<name>.yml` where PyYAML is installed.

## 3. Deploy

Two documented routes. Pick by where the agent should live.

**(a) Git, for an agent governed as code.** Paradime reads YAML agents from the repository's default branch only, so that a branch cannot change the agent that acts on it. A file on a feature branch is invisible to runs.

1. Create a branch, add `.dinoai/agents/<name>.yml`, and show the diff.
2. With approval, commit, push and open a pull request against the default branch (local git and `gh`, or the MCP `create_pull_request` tool following its schema).
3. The agent is live once the pull request is merged. The user merges it; do not merge on their behalf unless asked.
4. Optional, with the **DinoAI admin** capability: import the files into the workspace's agent definitions with `SyncAgents.graphql` and follow the job with `SyncJob.graphql`. The sync replaces a workspace agent that has the same slug as a file, and never deletes one.

**(b) Administration API, for a workspace agent with no file.** GraphQL operations to create, read, update and delete agent definitions, set the agent graph, sync from code, change DinoAI settings and set consumption budgets. Per the docs these DinoAI operations are available on every plan and need the **DinoAI admin** capability group; environments and integrations are Enterprise. Each operation is a `.graphql` file in `references/graphql/`. Inputs, the replace-everything behavior of update and graph, and error codes: [references/admin-api.md](references/admin-api.md). Read it before any mutation.

```bash
python3 "$KIT/scripts/paradime_api.py" graphql \
  --query-file "$SKILL/references/graphql/Agents.graphql"
```

The API refuses to create, update or delete an agent that came from `.dinoai/agents/` (`CONFLICT`): change the YAML instead. When a workspace agent and a YAML agent share a reference, the workspace copy wins.

A third route is the app: **DinoAI Agent > Agents > New agent**, then **Deploy** with **Just here** (workspace, live at once) or **Open a pull request**. Mention it when the user prefers a UI.

## 4. Run and test

Commands, flags, SDK methods, statuses and the GraphQL documents: [references/run-and-follow.md](references/run-and-follow.md).

```bash
python3 "$KIT/scripts/dino_agent.py" run --agent NAME --message "TASK"
python3 "$KIT/scripts/dino_agent.py" status --session ID --steps
python3 "$KIT/scripts/dino_agent.py" send --session ID --message "FOLLOW-UP"
```

- Statuses: `QUEUED`, `RUNNING`, then terminal `COMPLETED`, `FAILED`, `EXPIRED` (the agent pod never started) or `STOPPED` (stopped before it finished; the SDK and kit script model it).
- `--base-branch` starts the run from a branch, tag or commit. `--model-family` overrides the agent's family for that run; an unknown slug runs on the default family and returns a `warning`.
- The session stays alive 24 hours after the last message, so `send` continues it with full context.
- To post one run into an existing Slack thread, trigger with `TriggerDinoaiAgentRun.graphql` and `"slack": {"channel": "<channel ID>", "threadTs": "<thread timestamp>"}` (both required), or the SDK's `slack_channel` and `slack_thread`.
- Other clients: `paradime dinoai --agent NAME --message "..."` (flags `--agent/-a`, `--message/-m`, `--session/-s`, `--model-family`), and the SDK's `paradime.dinoai_agents.trigger_run`, `trigger_run_and_wait`, `send_message`, `get_run`.

### Test plan for a new agent

Each step starts a session and spends credits: show the command and get a yes.

1. **Confirm it resolves.** After the merge or create, check the agent is visible: `Agents.graphql` (admin capability), or the Agents page in the app. Otherwise step 2 will tell you.
2. **Dry prompt.** Make it describe its plan without acting:
   `run --agent NAME --message "Dry run. Do not change anything, do not post anywhere, and do not run queries. For this task: <a real task>. Reply with (1) the steps you would take, (2) each tool you would call and why, (3) anything you need that you do not have."`
   Read the answer against the design: steps in the right order, only intended tools named, missing integrations or tools called out. Then read the steps (`status --session ID --steps`): only read tools should appear.
3. **Real run on a small scope.** One model, one schedule, one pull request, not "all". If the agent posts to Slack, point the test at a test channel first or tell the user where it will post.
4. **Read the steps.** `status --session ID --steps` and list every `toolName`. Each must be in the allow-list and expected for the task. A refused tool call means the list is too narrow or the goal asks for something the agent may not do; an unexpected write means the list is too wide. Use `--include-tool-io` only to settle a doubt, since it returns raw query results.
5. **Check the output** where it should land (Slack thread, pull request, final message) and that the final message states any assumption the agent made.
6. **Fix and repeat.** Change the YAML through the same deploy route. Use `send` on the same session only to ask the agent why it did something.

For agents that delegate, test the child first: [references/delegation.md](references/delegation.md).

## 5. Schedule and integrate

[references/schedule-and-integrate.md](references/schedule-and-integrate.md) has the lifecycle, limits and CI examples.

- **Bolt schedule**: the command is `paradime dinoai --agent=<name> --message="<task>"` in the schedule's `commands` (UI command type **Run DinoAI Background Agent**). No API keys: Bolt runs the agent natively. Each run is a fresh session, Bolt waits up to 1 hour, and the Bolt run passes or fails with the agent. Creating the schedule on cron, on merge or after another schedule is the `bolt-create-pipeline` skill: hand it this command.
- **Incoming webhook**: a schedule with `trigger_on_webhook: true` passes the request's JSON body (64 KB or less) to the agent as data inside its task.
- **CI or any HTTP client**: an account API key with the **DinoAI agent API** capability in the caller's secret store, then the CLI (exits non-zero on a failed run), the SDK, or the trigger and poll GraphQL documents.
- **Pull requests**: select the agent as a custom reviewer in DinoAI Code Review, or use the DinoAI GitHub Action.

## 6. Operate

[references/operate.md](references/operate.md) covers sessions, credits, budgets and a symptom table.

- **Sessions**: list and get them through the MCP agent-session tools where present; with only the API, keep the session id from each run and read it with `status`. The app's sessions list searches by title or id and has the **Stop** button.
- **Credits and budgets**: spend per agent is on **Settings > Budget & Consumption > DinoAI Credits**. Cap an agent with `SetAgentBudget.graphql` (`monthlyAllowance` in credits: 2M in the app is `2000000`), after the user approves the exact target and number.
- **"Agent not found"**: the reference must match the name or slug exactly (case aside), the agent must be deployed (default branch or workspace), and two agents must not share the name. [references/naming-and-slugs.md](references/naming-and-slugs.md).
- **`EXPIRED`**: the pod never started. Read `startup_steps`, then trigger again.
- **`FAILED`**: read the last message and steps. At start-up, suspect an unknown `environment` slug or a `baseBranch` that does not exist; mid-run, a refused tool, a disconnected integration or a query over the time limit.

## Report to the user

After each stage say what exists now and where: the file path and pull request link, or the agent slug and workspace; the session id, status and the tools the test run used; the schedule or workflow that triggers it; any budget set. State plainly what was not done or not verified.
