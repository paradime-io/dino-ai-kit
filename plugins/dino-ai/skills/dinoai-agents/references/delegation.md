# Agent-to-agent delegation

Source: https://docs.paradime.io/products/dino-ai/programmable-agents/agent-to-agent-delegation.

## Decide whether to delegate at all

| Need | Use |
| - | - |
| A quick read-only lookup inside the same run | `run_subagent`: runs in the same pod, synchronously, returns its findings inline. No YAML, no Slack thread, no callback. Always available. It inherits the parent's tool gating and has no terminal, git or SQL, so give it files to read. |
| A durable specialist with its own tools, or work that must run in parallel | `invoke_agent`: starts a named agent in its own pod, asynchronously, with its own tools and its own Slack thread. |
| One job that one allow-list covers | No delegation. A second agent doubles the sessions to pay for and to read. |

## Configure the parent

Both are required:

```yaml
tools:
  mode: allowlist
  list:
    - invoke_agent

agents_squad:
  - test-maintainer
```

`agents_squad` lists the child agents by name. Each child is its own `.dinoai/agents/<name>.yml` (or workspace agent) with its own allow-list. Deploy the children before the parent, or the parent's first delegation finds nothing.

## Limit depth

Depth is limited by whether `invoke_agent` is in a child's allow-list. Give `invoke_agent` to orchestrators only, and leave it out of leaf agents: the chain stops there.

## Get the child's result back

- **Callback (push)**: the parent passes `callback_session_id` to `invoke_agent`. The parent pod idles until the child calls `notify_parent_session`, then wakes with the child's output as its next input. `notify_parent_session` is not one of the always-available tools, so put it in the child's allow-list. Write the child's goal so it always calls back, on failure too.
- **Status check (pull)**: `check_delegated_agents` reports, for every agent the session delegated to, the agent name, session id, run status and latest output. Use it when the parent is asked how the children are doing.
- The two combine: delegate most children fire-and-forget, give one a callback, and pull status when asked.

The parent does not idle forever: it stays alive up to its inactivity timeout (24 hours) and hard lifetime limit (48 hours). If the child takes longer, or never calls back, the parent shuts down.

## Slack

Each child posts to its own thread in its channel when it has a `slack.channel`. An orchestrator that fans out several issues gets one session and one thread per issue.

## Follow a delegated run from outside

The parent's run lists its children in `childSessionIds`. Read each child like any session:

```bash
python3 "$KIT/scripts/dino_agent.py" status --session <parent id>
python3 "$KIT/scripts/dino_agent.py" status --session <child id> --steps
```

Every child is a session of its own and spends credits.

## Through the Administration API

Delegates are not part of an agent's `spec`. `setDinoAiAgentGraph` replaces every delegation in the workspace at once, a cycle is refused, and agents imported from YAML keep the delegates their file lists. See [admin-api.md](admin-api.md).

## Test a delegating pair

1. Test the child alone first, with the test plan in SKILL.md.
2. Dry-run the parent: ask it which agents it would invoke and with what message, without invoking.
3. Run the parent on a small scope, then read `childSessionIds` and the steps of parent and child: the parent's steps should show one `invoke_agent` per intended child and no tool outside its list.
