# Running SQL over the Paradime API: the DinoAI agent route

Use this route only when the session has no Paradime MCP `run_sql_query` tool.

## Why an agent

The public Paradime GraphQL API and the `paradime-io` SDK have no operation that executes SQL
on the warehouse. What they do have is the DinoAI Programmable Agents API: it starts a DinoAI
agent session inside the workspace, and that agent has a SQL Execution Tool (`run_sql_query`)
backed by the workspace's warehouse connection. The kit script `dino_agent.py` starts the
session, waits for the agent's answer and prints it. `dataset.py fetch` wraps the same call and
parses the CSV out of the answer.

## Preconditions

| Requirement | How to tell | Who fixes it |
| - | - | - |
| API key with the "DinoAI agent API" capability | `paradime_api.py check` lists the key's capabilities; the trigger fails otherwise | Whoever creates API keys (Settings, API Keys). A key keeps the capabilities it was created with, so this means a new key |
| DinoAI programmable agents enabled on the workspace | The trigger mutation is refused | A workspace admin, with Paradime support if the feature is not on the plan |
| SQL Execution Tool turned on | The agent answers that it cannot run SQL | A workspace admin: Settings, DinoAI section, toggle "SQL Execution Tool" on. Only admins can |
| A warehouse connection for agents | The agent reports a connection error | A workspace admin, Settings, Environments |

## Cost and consent

- An agent session consumes **DinoAI credits**: for the tokens the agent processes, for each
  tool it uses, and more for complex operations. One query is a small session, but it is not free.
- The query also uses warehouse compute, like any query.

Before the first agent-run query in a conversation, tell the user that this route starts a
DinoAI agent session that consumes credits, and wait for a yes. After that, read queries in the
same task do not need a new confirmation. Write statements always do (SKILL.md, "Write statements").

Keep sessions small: send one statement per session with an exact instruction, and do not ask
the agent to explore.

## Timeouts

| Warehouse | Behaviour |
| - | - |
| Snowflake | The agent's `run_sql_query` waits up to 60 seconds. A query still running after that keeps running in Snowflake and the tool returns its `query_id`. The agent collects the rows later with `get_sql_query_result` or stops the query with `cancel_sql_query`. Snowflake stops the query on its own after 15 minutes, and Paradime cancels the session's running queries when the session stops |
| All others | The query must finish within the 5-minute tool limit |

`dino_agent.py` and `dataset.py fetch` wait 900 seconds by default (`--timeout`). Exit code 6
means the script stopped waiting and the session continues in Paradime: check it with
`python3 "$KIT/scripts/dino_agent.py" status --session <id>`. A query that needs minutes is a
query to rewrite (narrower date range, fewer columns, more aggregation), not one to wait for.

## Storing a result: `dataset.py fetch`

```bash
python3 "$KIT/scripts/dataset.py" --dir . fetch --name orders_by_day \
  --sql-file query.sql --dialect snowflake --limit 500
```

It checks the statement with the SQL guard (and refuses anything that is not read-only), sends
the guarded SQL to an agent with an instruction to run it unchanged and reply with CSV only,
then writes `queries/orders_by_day.sql`, `data/orders_by_day.csv` and the entry in
`data/manifest.json` (rows, columns with inferred types, `fetched_at`, `row_limit`,
`truncated`, `backend`).

| Exit code | Meaning |
| - | - |
| 0 | stored |
| 1 | blocked by the guard; the output holds the guard's reasons |
| 5 | the agent run failed, expired or was stopped |
| 6 | still running at the timeout |
| 7 | the reply held no usable CSV, or the CSV was malformed (repeated column name, ragged rows). Alias duplicate columns in the SQL and rerun |
| 2, 3, 4 | credentials missing, transport error, GraphQL error (from `paradime_api.py`) |

`--agent NAME` runs a named agent (a file under `.dinoai/agents/` in the repository, without
`.yml`) instead of an ad hoc one. Use it when the workspace has an agent restricted to SQL.

## A one-off query: `dino_agent.py run`

Guard the statement first, then send the guard's `sql` value:

```bash
python3 "$KIT/scripts/sql_guard.py" check --file query.sql --dialect snowflake   # take .sql from the output

python3 "$KIT/scripts/dino_agent.py" run --message 'Run this SQL query against the connected warehouse exactly as written, with the SQL execution tool. Do not change it, do not run any other statement, and do not edit any file.

select order_date, count(*) as orders
from analytics.prod.fct_orders
where order_date >= dateadd(day, -7, current_date())
group by order_date
order by order_date
LIMIT 100

Reply with only the complete result as CSV in one fenced block, with a header row. If the query fails, reply with the warehouse error message.'
```

SQL usually contains single quotes, which end a single-quoted shell string. Write the whole
message to a temporary file and pass it with `--message "$(cat "$TMPDIR/prompt.txt")"`.

The script prints one JSON object: `agent_session_id`, `status` (`COMPLETED`, `FAILED`,
`EXPIRED`, or still `QUEUED` or `RUNNING` at a timeout), `timed_out` and `messages` (the
agent's reply). Exit code 5 means the run failed, 6 that it timed out.

For an approved write statement, use the same call with the statement checked by
`sql_guard.py check --allow-write`, and ask the agent to reply with the warehouse's response
instead of CSV.

## The rows pass through the agent

Over this route the agent, a language model, copies the tool's output into its reply. It can
round a number, drop a row or reformat a value. For figures that will be reported or charted:

- Prefer the MCP `run_sql_query` tool when it exists, and store its CSV with `dataset.py save`.
- Keep results small and aggregated: fewer cells, fewer chances of a copy error.
- Check the row count in the reply against a `COUNT(*)` when it matters.
- To see the tool's raw output, read the session's steps:
  ```bash
  python3 "$KIT/scripts/dino_agent.py" status --session <id> --steps --include-tool-io --max-chars 20000
  ```
  Tool input and output can hold raw query results, so treat that output like the result
  itself: do not write it to a committed file or paste it into chat in full.

## Follow-ups

An agent session stays available for up to 24 hours after its last message. To run a refined
query in the same session, guard the new statement and send it with
`python3 "$KIT/scripts/dino_agent.py" send --session <id> --message "..."`. Start a new session
for an unrelated question, because long sessions cost more credits per message.
