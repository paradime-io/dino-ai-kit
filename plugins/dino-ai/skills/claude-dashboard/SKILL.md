---
name: claude-dashboard
description: Builds a dashboard inside Claude, as a Claude artifact made from the Data template, whose charts query the warehouse through the Paradime connector each time someone opens it - every chart shows its SQL and when it was refreshed, and every viewer sees the data their own Paradime access allows. Pulls the metrics through Paradime, writes guarded, aggregated SQL for each chart, tests every query in the session, then builds and checks the dashboard. Falls back to a dashboard with a fixed copy of the data when Paradime is not connected to Claude as a connector. Use in Claude Code, Claude Desktop or claude.ai for "build a dashboard for these metrics", "build a React dashboard", "make a dashboard in Claude", "dashboard artifact", "a live KPI page", "a metrics page I can share with my team", "scorecard", "track signups every week". Not for a dashboard file or app to host elsewhere (data-visualization, react-data-app, streamlit-app), not in Codex, Cursor or Grok, and not for a one-off number (sql-query).
license: Paradime Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# Dashboard in Claude

Build the dashboard where the user already works: a Claude artifact, a live page on claude.ai that opens beside the conversation and can be shared with the organization. Claude's **Data** template draws it; Paradime supplies the numbers.

## How it works, and what to tell the user

- Each chart is one dataset, and each dataset is one call to the Paradime connector's `run_sql_query` tool with a fixed SQL statement. The template runs the calls in the viewer's browser through claude.ai when the page opens, and shows each chart's query and when it was last refreshed.
- Every viewer's calls go through **their own** Paradime connection, with their own Paradime role. Two people can see different numbers, and a viewer without Paradime connected sees the page without its data. Live sharing (beta) instead runs the calls on the sharer's access for everyone it is shared with: check what the dashboard shows before turning it on.
- The page holds no credential and never talks to the warehouse itself. The statements are fixed when you build the dashboard; a viewer cannot change them.

## Pick the route

| What the session has | Route |
| - | - |
| Artifacts (Claude Code signed in to claude.ai with `/login`, Claude Desktop, claude.ai on a Pro, Max, Ultra, Team or Enterprise plan), the **Data** template, and Paradime added to claude.ai as a **connector** | **Live**: the main workflow below |
| Artifacts and the Data template, but Paradime only as a local MCP server or an API key | **Fixed copy**: see "Without the Paradime connector" |
| No artifacts (Codex, Cursor, Grok, Claude Code with an API key or on a cloud provider) | Not this skill: use `data-visualization` for a dashboard file, or `react-data-app` for a React app to host |

How to tell:

- **Artifacts and the template.** In Claude Code, the Artifact tool exists and its list of artifact templates (types) includes **Data**. On Team and Enterprise plans an Owner can switch the template or connector calls off (**Organization settings > Artifacts** and **Enable artifact connectors**); if so, say who can turn it on.
- **The Paradime connector.** A claude.ai connector's tools appear in Claude Code with a `claude_ai_` prefix in their name (for example `mcp__claude_ai_Paradime__run_sql_query`), and `/mcp` lists it as `claude.ai Paradime`. The `plugin:paradime:paradime` server that this kit's plugin adds is local to Claude Code: it can supply data while you build, but a published page cannot call it.
- **Adding the connector**, when the user wants live charts: in Claude, **Settings → Connectors → Add custom connector**, name `Paradime`, URL from Paradime **Settings → MCP Access**, then **Connect** and approve the Paradime consent screen (it should name Claude). The tools appear in the next chat or session. Custom connectors need a Pro, Max, Team or Enterprise plan.

## Workflow (live)

### 1. Pin down what the dashboard is for

From the conversation, or by asking once: the decision or question it serves, the metrics and their exact definitions (net or gross, which statuses count, which date), the time range and grain, the breakdowns, and who will open it. Each filter a viewer can change is a column the query must return or a placeholder in its SQL (step 4), so agree on at most two or three.

### 2. Find the definitions and the tables

Use a metric definition the data team already agreed before writing one of your own, so the dashboard counts what every other report counts. Read [references/metric-sources.md](references/metric-sources.md), which covers, in this order:

- **Snowflake semantic views**: find them in `INFORMATION_SCHEMA.SEMANTIC_VIEWS` and `SEMANTIC_METRICS`, and query them with the `SEMANTIC_VIEW(...)` clause, so Snowflake computes the metric.
- **dbt metrics and semantic models**: their definitions from the Discovery API and the YAML in the repository, turned into SQL against the model they are built on.
- **Mart model columns**, through the `discovery-metadata` skill (dbt models, columns, descriptions) or `warehouse-metadata` (schemas and tables).

Note the warehouse type for the SQL dialect, and which definition each chart will follow.

### 3. Write one aggregated statement per chart

A query result is capped at 1,000 rows and every viewer's browser runs every query on every load, so each statement returns exactly the rows its chart draws, already grouped:

- a monthly trend by region: `group by month, region` (24 x 5 = 120 rows);
- a ranking: `order by ... limit 15` kept in the statement (the guard leaves it there), with the rest summed as `Other` in SQL;
- a headline number: a one-row query; a ratio: numerator and denominator columns, divided in SQL;
- no raw rows, no `select *`, no personal fields unless the user asked for them.

Qualify every table fully (`database.schema.table`): a viewer's connection may sit in another default database or workspace. The `sql-query` skill owns dialects and the guard rules; follow it.

### 4. Guard and test each statement

For each statement:

```bash
python3 "$KIT/scripts/sql_guard.py" check --file <chart>.sql --dialect <warehouse> --limit 1000 --limit-argument
```

`KIT` is the kit root the session hook prints as `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above this file. Only a statement with `"allowed": true` and `"read_only": true` goes on a dashboard: a stored call runs for every viewer, so a dashboard never holds a write. Use the guard's `sql` and `limit.value`.

Show the user the statements, then run each once through the **connector's** `run_sql_query` (not the local server), with `query` set to the guard's `sql` and `limit` to its `limit.value`. The template stores the call exactly as it worked in your session. Check each result:

- **Truncated**: rows equal to the limit means rows are missing. Aggregate further and test again.
- **Plausible**: zero rows, a lone null or a total far from what the user expects usually means a wrong filter or table.
- **Shape**: the column names the chart will use, and which values come back as text (numbers and dates often do). The tool returns CSV, and the order of rows is not guaranteed: the page sorts what it draws.

A filter that goes into the SQL is a `{{name}}` placeholder in `query`, with a rule that limits it to a fixed list of values or a date. Never let a free-text value into SQL. Guard the statement with each kind of value substituted. Filtering rows already fetched, in the page, is simpler and is the default.

### 5. Create the dashboard from the Data template

Create the artifact from the **Data** template and follow the instructions it returns: they say how to write the page and its datasets, and how to read whether the page ran. For Claude Code, that is the Artifact tool's template list and its `type_url`; in claude.ai, ask for a Data artifact. What this skill adds:

- One dataset per tested call, with `source` `{"kind": "call", "connector": "<the connector's name as the user added it>", "tool": "run_sql_query", "args": {"query": "<guard sql>", "limit": <limit.value>}}` and `langs` `{"query": "sql"}`, so viewers see the SQL formatted. Copy the `args` byte for byte from the call that worked.
- A dataset `title` that names the metric ("Net revenue by month and region"), and a `description` that states its definition, which source it follows (the semantic view, the dbt metric, or the column), and the time range.
- The dashboard title states the main finding only when the data you tested supports it ("Net revenue up 18% year on year, led by EMEA"). Never state a number you have not seen in a result.
- One chart per question, the finding first: headline numbers, then the main chart, then supporting charts, then a table. At most four coloured series.

### 6. Check it and hand it over

Read the template's run report as its instructions say, fix what it confirms, and do not loop on it. Then tell the user, in a few lines:

- What the dashboard shows and the definitions you assumed.
- That each chart runs its query through each viewer's own Paradime connection when they open it, so viewers need the Paradime connector and see what their Paradime role allows; with live sharing, everyone sees the sharer's results.
- That opening the page runs every query on the warehouse, so it uses warehouse compute per view.
- How to change it: ask Claude, or edit in the artifact.
- **If it should happen again**, every week or whenever a number moves, offer to turn it into a DinoAI agent that runs this analysis on a schedule and posts it to Slack (the `dinoai-agents` skill, which has a weekly digest and an anomaly investigator to start from).

## Without the Paradime connector

When the session has artifacts but Paradime only as the plugin's local server or an API key, the page cannot query on its own. Offer the user the choice:

1. **Add the connector** (see "Pick the route"), then continue with the live workflow. Best for anything people will reopen.
2. **A fixed copy**: fetch each dataset in the session (step 4, through the local MCP tool, or `dataset.py fetch` on the API route), attach each CSV to the Data artifact as a file dataset marked fixed, and say on the page and to the user that the numbers are as of the fetch time and do not refresh. Everyone who can open the artifact can read the whole attached file, whatever their own Paradime access, so attach only aggregates the user agrees to share.

## Limits

- 1,000 rows per query. `run_sql_query` is documented for Snowflake, BigQuery, Databricks and Redshift.
- Each view runs every query; a page waits about two minutes for an answer, so a slow query needs a narrower range or a pre-aggregated model.
- Connector calls from artifacts need Claude Code v2.1.209 or later, and claude.ai plans with connectors in artifacts (Pro, Max, Ultra, Team, Enterprise).
- Viewers who open a public link without signing in, or from outside the organization, see the page without its live data.
