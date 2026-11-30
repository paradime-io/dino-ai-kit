# Worked example: an agent that analyses the week and posts it to Slack

From one request to a scheduled agent, following the steps in `SKILL.md` and Paradime's guide "Weekly Metrics Pulse Reporter". The finished file is [../assets/weekly-metrics-reporter.yml](../assets/weekly-metrics-reporter.yml). [use-cases.md](use-cases.md) lists more agents built the same way.

> "Every Monday, have an agent go through last week's product metrics, tell #product-metrics what moved and why, and flag anything we shouldn't trust."

## 1. Is an agent the right tool?

A fixed query on a schedule would be a Bolt schedule, and a chart would be a dashboard. This job needs judgment across several tools: decide whether a source is fresh enough to trust, which changes are meaningful, and which segment explains each one, then write it up for people. It recurs and its scope can be written down. So an agent fits.

## 2. Design

What the repository and catalog told us before asking anything: the metrics come from `analytics.marts.fct_user_daily_activity`, the warehouse is BigQuery, and no existing agent does this. What we asked the user: the channel (given), the five metrics and what counts as a meaningful change, and the segments to break a change down by (market, device OS).

| | |
| - | - |
| Name | `weekly-metrics-reporter` |
| What it does | Checks the sources and models are healthy, computes five metrics for last week and the week before, splits each meaningful move by segment, posts one digest |
| Tools | `read_file` (the spec file), `get_all_sources`, `get_model_health`, BigQuery column listing, `run_sql_query` **(executes SQL)**, `post_slack_message` **(writes to Slack)** |
| Environment | An Agent environment whose BigQuery connection uses a read-only role on the marts |
| Model | Workspace default |
| Output | `#product-metrics`, every message (`updates: all`), so the kickoff and progress notes show |
| Trigger | Bolt schedule, `0 8 * * 1` |

Why these choices:

- **Definitions in a spec file.** The metrics, their tables, thresholds and segments go in `.dinoai/specs/weekly-metrics.md`, which the goal reads first. Analysts change a definition with a pull request; the agent does not change.
- **Health before numbers.** `get_all_sources` and `get_model_health` come first, so a source that did not refresh lands in CAVEATS instead of being reported as a drop.
- **The digest has a fixed shape** (MOVED, STABLE, CAVEATS) so readers learn where to look, and a chart only when one metric moved a lot.
- **`run_sql_query` is the risky tool.** The docs do not say it is read-only; it can do what the connection's role allows. The backstory says SELECT only, and the Agent environment's role is the real boundary. Creating that environment and its connection is steps 5 and 6 of the `paradime-create-workspace` skill, or **Settings → Environments** in the app.
- **No `run_terminal_command`, no `write_file`.** Nothing to commit, so no way to.

A spec file to start from:

```markdown
# Weekly metrics

Source: analytics.marts.fct_user_daily_activity (one row per user per day; activity_date is the date).
Meaningful change: 5% or more week over week. Segments: market, device_os.

| Metric | Definition |
| - | - |
| New registrations | count of users whose registered_date is in the week |
| Weekly active users | distinct user_id with any activity in the week |
| Core feature adoption | share of the week's new users with used_core_feature = true |
| Product page views | sum of product_page_views |
| Partner link clicks | sum of partner_link_clicks |
```

## 3. Build

Start from the asset, change the channel and the warehouse listing ids, and save it as `.dinoai/agents/weekly-metrics-reporter.yml` with the spec file next to it. Check it parses:

```bash
python3 -c "import yaml,sys; yaml.safe_load(open(sys.argv[1]))" .dinoai/agents/weekly-metrics-reporter.yml
```

## 4. Deploy

Git route: branch, commit both files, open a pull request against the default branch; the user merges it. Paradime reads agents from the default branch only. Or build it in the Agent app from the `analytics-responder` template and choose **Just here** to tune it live, as the guide suggests.

## 5. Test

Each run spends credits and uses warehouse compute: show each command and get a yes.

1. **Dry run.**

   ```bash
   python3 "$KIT/scripts/dino_agent.py" run --agent weekly-metrics-reporter --message "Dry run. Do not run queries and do not post to Slack. For the week of 2026-11-16: reply with the steps you would take, each tool you would call and why, and the queries you would run."
   ```

   Check that the spec file is read first, health checks come before queries, and the queries aggregate.

2. **One real run.** In Bolt, add the **Run Paradime DinoAI Agent** command with the agent and the task below, and choose **Run now**; the agent's messages stream into the run log and the digest lands in the channel. Point `slack.channel` at a test channel first if the team prefers.

3. **Read the steps.** `python3 "$KIT/scripts/dino_agent.py" status --session <id> --steps`: every `toolName` in the allow-list, every SQL statement grouped and date-filtered. Recompute one number yourself through the `sql-query` skill.

4. **Ask a follow-up in the thread**, mentioning `@Paradime` ("does that drop hold outside the US?"). It resumes the same session and answers from the same context.

## 6. Schedule

```yaml
schedules:
  - name: weekly metrics pulse
    slug: weekly-metrics-pulse
    environment: production
    git_branch: main
    commands:
      - paradime dinoai --agent=weekly-metrics-reporter --message="Run the weekly metrics check for the last complete week and post the digest to the product-metrics Slack channel."
    schedule: "0 8 * * 1"
    timezone: Europe/London
```

Hand it to the `bolt-create-pipeline` skill. Use the workspace's real Bolt environment slug: in a workspace made through the API it is generated, not `production`. Each run is a fresh session, waits up to an hour, and fails the Bolt run if the agent fails.

## 7. Grow it

- **A monthly deep dive**: a second schedule on the same agent with the task "Compare the last complete month against the previous three months", a day before the monthly review.
- **Business context**: point the spec at a table of campaigns, releases and outages, and have the agent mention events that overlap a move.
- **A budget**: with the **DinoAI admin** capability, cap the agent's monthly credits with `SetAgentBudget.graphql` once the user picks a number.
