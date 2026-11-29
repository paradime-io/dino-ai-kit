# Worked example: an agent that does data work

From one request to a scheduled agent, following the steps in `SKILL.md`. The finished file is [../assets/weekly-metrics-analyst.yml](../assets/weekly-metrics-analyst.yml).

> "Build an agent that checks our revenue, orders and new customers every Monday, tells #weekly-metrics what changed and why, and doesn't touch anything."

## 1. Is an agent the right tool?

A fixed query on a schedule would be a Bolt schedule. This job needs judgment over several tools: decide which segments explain a change, check whether a model is broken before trusting its numbers, and write a summary. It recurs and its scope can be written down. So an agent fits.

## 2. Design

What the repository and catalog told us before asking anything: the marts are `fct_orders` and `dim_customers`, the warehouse is Snowflake, there is no existing agent with a similar job, and `.dinorules` asks for UTC dates. What we asked the user: the Slack channel (given), whether it may change anything (no), and the trigger (every Monday at 07:00 UTC).

| | |
| - | - |
| Name | `weekly-metrics-analyst` |
| What it does | Computes three metrics for last week, compares with the week before and the same week last year, explains moves over 10% by region, channel and category, checks model health first |
| Tools | `search_catalog`, `get_node_details`, `get_model_health`, `get_lineage`, Snowflake table and column listing, `run_sql_query` **(executes SQL)**, `post_slack_message` **(writes to Slack)**, plus the repository read tools |
| Environment | A new Agent environment, `analytics-read-only`, whose Snowflake connection uses a role that can only `SELECT` the marts |
| Model | Workspace default |
| Output | `#weekly-metrics`, final message only |
| Trigger | Bolt schedule, `0 7 * * 1`, UTC |

Why these choices:

- **`run_sql_query` is the risky tool.** The docs do not say it is read-only: it can do whatever the connection's warehouse role allows. The backstory says SELECT only, but the real boundary is the role, so the design asks for an Agent environment with a read-only role. Creating that environment and its connection is the `paradime-create-workspace` skill's step 5 and 6, or **Settings → Environments** in the app.
- **No `run_terminal_command`, no `write_file`.** The agent has nothing to commit, so it gets no way to.
- **Model health before numbers.** A drop caused by a failed dbt run is a data problem, not a business change. `get_model_health` lets the agent say so instead of explaining a fake trend.
- **The goal is a numbered procedure with a stop.** Unattended runs never ask questions, so the goal says which week, which metrics, what counts as a large move, and what the post contains.

## 3. Build

Start from `assets/agent-template.yml`, keep only the keys used, and save the file as `.dinoai/agents/weekly-metrics-analyst.yml`. Swap the Snowflake listing ids for your warehouse's from [tools.md](tools.md). Check it parses:

```bash
python3 -c "import yaml,sys; yaml.safe_load(open(sys.argv[1]))" .dinoai/agents/weekly-metrics-analyst.yml
```

## 4. Deploy

Git route: branch, commit the file, open a pull request against the default branch, and the user merges it. Paradime reads agents from the default branch only, so the agent does not exist for runs until the merge.

## 5. Test

Each run spends credits and the real runs use warehouse compute: show each command and get a yes.

1. **Dry run.** Ask for the plan without acting:

   ```bash
   python3 "$KIT/scripts/dino_agent.py" run --agent weekly-metrics-analyst --message "Dry run. Do not run queries and do not post anywhere. For the week of 2026-11-16: reply with (1) the steps you would take, (2) each tool you would call and why, (3) the tables and columns you would query."
   ```

   Check the steps follow the goal's order, model health comes before any query, and the tables are the marts.

2. **Small real run, to a test channel.** Change `slack.channel` to a test channel on a branch only if the user wants to see the post format; otherwise ask the agent to answer in the run instead:

   ```bash
   python3 "$KIT/scripts/dino_agent.py" run --agent weekly-metrics-analyst --message "Only net revenue, for the week of 2026-11-16. Do not post to Slack: reply here with the message you would post."
   ```

3. **Read the steps.** `python3 "$KIT/scripts/dino_agent.py" status --session <id> --steps`. Every `toolName` must be in the allow-list; the SQL should be grouped queries with a date filter. Compare one number in the answer with a query you run yourself through the `sql-query` skill.

4. **Full run.** All three metrics, posting to the real channel, once the user is happy with the format.

## 6. Schedule

A Bolt schedule runs the agent with no API key. Hand the `bolt-create-pipeline` skill this command and the cron `0 7 * * 1` in UTC:

```
paradime dinoai --agent=weekly-metrics-analyst --message="Report the weekly metrics for the last full week, Monday to Sunday in UTC, as your goal describes."
```

Each scheduled run is a fresh session, waits up to 1 hour, and fails the Bolt run if the agent fails, so the `bolt-pipeline-status` skill shows a missed report as a failed run.

## 7. Operate

- **Budget.** With the **DinoAI admin** capability, cap the agent's monthly credits with `SetAgentBudget.graphql` once the user picks a number.
- **When a number looks wrong**, use `send` on that run's session to ask the agent which query produced it, then run that query yourself.
- **When the metric definitions change**, change the goal in the YAML and redeploy through a pull request. The task message on the schedule stays the same.
