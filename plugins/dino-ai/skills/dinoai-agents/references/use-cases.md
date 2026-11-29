# What to build: agent use cases

Each row is an agent that does a job end to end and delivers the result where people already are: a Slack thread, a pull request, a CRM record. Start from the kit file (`assets/`), the Agent app template, or the Paradime guide named in the row. Guides are under https://docs.paradime.io/guides/programmable-agents/.

## Analysis delivered to Slack

| Agent | Trigger | What lands in Slack | Start from |
| - | - | - | - |
| Weekly metrics digest | Bolt cron, Monday 08:00 | MOVED / STABLE / CAVEATS digest, the segment behind each move, a chart for the biggest move | [assets/weekly-metrics-reporter.yml](../assets/weekly-metrics-reporter.yml); guide `weekly-metrics-pulse-agent`; walkthrough [example-data-agent.md](example-data-agent.md) |
| Analyst in Slack | `@Paradime` mention or a DM | The answer, a table or chart, the SQL and the model used; follow-ups in the thread keep context | [assets/dinoai-slack-bot.yml](../assets/dinoai-slack-bot.yml); Agent app template `analytics-responder` |
| Metric anomaly investigator | Bolt, when the nightly build schedule completes | Only when a metric is off: data problem or business change, with evidence and the segments behind it | [assets/metric-anomaly-investigator.yml](../assets/metric-anomaly-investigator.yml) |
| Freshness and load watcher | Bolt cron, before the working day | Only when something is late: the table, how late, the schedule and run behind it, what is downstream | [assets/freshness-watchdog.yml](../assets/freshness-watchdog.yml); Agent app template `freshness-watchdog` |
| Monthly deep dive | A second Bolt schedule on the weekly agent, a day before the monthly review | The last month against the previous three | The weekly digest agent with a different task message |
| Warehouse cost report | Bolt cron, weekly | The most expensive dbt models, why, and a pull request that rewrites them | Guides `dbt-tm-model-query-cost-optimizer-snowflake`, `...-bigquery`; template `warehouse-cost-optimizer` |

## Analysis delivered to other tools

| Agent | Trigger | Output | Start from |
| - | - | - | - |
| Renewal prep | Bolt cron, Monday 07:00 | A usage note on each HubSpot company renewing in 30 days, one Slack line listing them | [assets/renewal-prep-reporter.yml](../assets/renewal-prep-reporter.yml); guide `renewal-prep-agent` |
| Data request intake | `@Paradime` in a requests channel | An interview in the thread, a duplicate check, then a Jira or Linear ticket | Guides `jira-intake-agent`, `linear-intake-agent` |
| Backlog implementer | Bolt cron or webhook on an "Agent Ready" ticket | dbt models with tests and docs in a pull request, linked on the ticket | Guides `jira-backlog-agent`, `linear-backlog-agent`, `github-issues-backlog-agent` |

## Pipeline reliability

| Agent | Trigger | Output | Start from |
| - | - | - | - |
| Bolt failure triage | Bolt self-healing, or a schedule after a failed run | Root cause posted to Slack, no change made | [assets/bolt-failure-triager.yml](../assets/bolt-failure-triager.yml) |
| Pipeline healer | Bolt self-healing | A fix pull request for a failed run | Guide `bolt-pipeline-healer`; template `bolt-pipeline-healer` |
| CI healer | Failed Turbo CI check | A fix committed to the pull request branch | Guide `bolt-ci-healer` |
| Incident commander | Airflow or any HTTP caller, through the API | Three specialist agents in parallel (logs, query profile, owners), one summary in `#incidents` | Guide `incident-commander`; [delegation.md](delegation.md) |
| Test failure analyst | After a build with failing tests | Which rows fail and why, posted to the thread | Template `test-failure-analyst` |

## Code quality

| Agent | Trigger | Output | Start from |
| - | - | - | - |
| dbt pull request reviewer | Every pull request | Review comments against the team's rules | [assets/dbt-pr-reviewer.yml](../assets/dbt-pr-reviewer.yml); guides `end-to-end-pr-reviewer`, `set-up-dinoai-code-review` |
| Impact assessor | Every pull request | Downstream models and exposures each change touches, breaking changes flagged | Guide `impact-assessor` |
| Test maintainer, docs backfiller | Bolt cron, weekly | Missing tests or descriptions written, validated, opened as a pull request | Guides `test-maintainer`, `doc-backfiller`; templates `docs-writer` |
| Data quality audit | Bolt cron, nightly | Models missing tests or docs, posted to Slack | [assets/data-quality-checker.yml](../assets/data-quality-checker.yml) |

## How these agents deliver analysis to Slack

- **One thread per run.** With `slack.channel` set and the default `answer_in: thread`, an agent's messages go to one thread in that channel. A kickoff line first and a short progress note when a step runs long tell the channel the run is alive; `updates: final` posts only the end result.
- **Charts.** In the Slack agent's threads, code blocks tagged `mermaid` are rendered to an image and uploaded to the thread, so an agent can post a line or bar chart (Mermaid `xychart-beta`) next to its numbers. `upload_file_to_slack` attaches a file, such as a CSV of the rows behind a number.
- **Follow-up questions.** A reply that mentions `@Paradime` in the agent's thread resumes the same session with its context, so a reader can ask "does that hold without the US?" and get an answer from the same queries.
- **Quiet when nothing happened.** Anomaly and freshness agents stop without posting when all is well. An alert channel that only speaks when something is wrong keeps people reading it.
- **Definitions in a spec file.** Metrics, tables, thresholds and segments live in a markdown file such as `.dinoai/specs/weekly-metrics.md`, read at the start of every run. Analysts change a definition with a pull request without touching the agent. Repository skills (`.claude/skills/<name>/SKILL.md` and the other standard folders) load into programmable agents too, for longer playbooks.
- **Check the data before the numbers.** `get_all_sources` and `get_model_health` before any query separate "conversion dropped" from "the table did not refresh".
- **Read-only by default.** Analysis agents get `run_sql_query` and read tools, never `write_file` or `run_terminal_command`, and run in an Agent environment whose warehouse role can only read the marts.
