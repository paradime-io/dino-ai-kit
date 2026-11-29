# Schedule an agent and call it from other systems

Sources: Triggering from Bolt, the Run DinoAI Background Agent command settings page, and the guides "Run an agent with Bolt", "Run an agent from a webhook", "PR reviewer with the DinoAI GitHub Action" and "End-to-end PR reviewer".

## Pick the trigger

| The agent should run | Use |
| - | - |
| On a cron, after another schedule, on a pull request merge, in a Turbo CI run | A Bolt schedule with the agent command |
| When another tool sends an event (Jira, PagerDuty, GitHub) | A Bolt schedule with an incoming webhook trigger |
| When a Bolt run fails | Bolt self-healing pointed at the agent |
| On every pull request, as a reviewer | DinoAI Code Review with the agent as a custom reviewer, or the DinoAI GitHub Action |
| From a workflow you orchestrate (Airflow, Lambda, CI) or with multi-turn follow-ups | The API, SDK or CLI |
| When someone mentions `@Paradime` in Slack | The agent named `dinoai-slack-bot` |
| From another agent | `invoke_agent`, see [delegation.md](delegation.md) |

## Bolt schedule

The Bolt command is the `paradime dinoai` CLI, written into the schedule's `commands`:

```
paradime dinoai --agent=<name> --message="<task>"
```

| UI field | CLI flag | Notes |
| - | - | - |
| Agent Name | `--agent=<name>` | Must match an existing agent: a `.dinoai/agents/<name>.yml` on the schedule's git branch, or an agent built in the app. |
| Task | `--message="<task>"` | The agent's opening user message. One quoted string; single or double quotes. |

In the Bolt UI the command type is **Run DinoAI Background Agent** (some pages call it **Run Paradime DinoAI Agent**): **Add command**, pick the agent, write the task, save, set the trigger, deploy. **Schedule** on an agent's row on the Agents page opens a new schedule with the command already added.

As schedules-as-code, from the docs:

```yaml
schedules:
  - name: nightly data quality
    slug: nightly-data-quality-f6g7h8
    description: "Nightly DinoAI sweep over staging models"
    owner_email: data-team@acme.io
    environment: production
    git_branch: main
    commands:
      - paradime dinoai --agent=data-quality-checker --message="Audit all staging models for missing tests and post a summary to the data-quality-alerts Slack channel"
    schedule: "0 2 * * *"
    timezone: UTC
```

Creating, changing and deploying the schedule, including cron, on-merge and run-after-another-schedule triggers, belongs to the `bolt-create-pipeline` skill. Hand it the command line above and the trigger the user wants. Deploying a schedule needs the user's approval.

What to know about a Bolt-triggered run:

- **No API keys.** Bolt runs the agent natively inside the workspace. A schedule that only runs agents needs a connected git repository but no warehouse connection or dbt project.
- **Fresh session per run.** No continuity from one schedule run to the next. Write the task so it stands alone. Multi-turn continuity needs the API.
- **Bolt waits.** The command blocks until the agent reaches a terminal state, with a 1 hour timeout. The Bolt run exits `0` when the agent reaches `COMPLETED` and `1` on `FAILED` or `EXPIRED`.
- **Logs.** The agent's messages stream into the command's stdout and so into the Bolt run logs. The `bolt-pipeline-status` skill reads them.
- **Sessions.** The run appears under the **Bolt** source in the agent sessions panel, and can be replied to there.
- **Notifications.** Slack output set in the agent YAML still fires, independently of the schedule's own notifications.
- **Overlapping runs.** If every command in the schedule is a `paradime dinoai` command, up to 5 runs can be in progress at once. At 5, a manual or API trigger is refused with `This schedule already has 5 runs in progress (limit 5). Wait for one to finish.` and a cron fire is skipped without a history entry. A schedule that mixes agent commands with other commands runs one at a time. Keep an agent in its own schedule unless it must run after dbt commands in the same run.
- **Task wording.** Be specific and name concrete inputs such as table names or time windows. The run is unattended: the agent will not ask.

## Incoming webhook

Give the schedule an incoming webhook trigger and point the other tool at its Trigger URL.

- When the request body is a JSON object or array of 64 KB or less, Bolt adds it to the agent's task inside a `<webhook_payload>` block, marked as data the agent must not follow as instructions. The agent cannot read the payload any other way.
- Refer to "the webhook payload" by name in the task, and tell the agent to stop when the payload is missing: a test request, an empty body, a non-JSON body or one over 64 KB still starts the run, and the block says why there is no body.
- Anyone who can create the ticket or alert can put text in the body. Put every instruction in the task and give the agent only the tools it needs.
- As code: `trigger_on_webhook: true` with `schedule: "OFF"`. The file does not create the Trigger URL: after deploying, a person creates it in the schedule's **Trigger URLs** card and copies the URL and the Authorization header. The secret shows only once. Never ask the user to paste it into chat.
- Each request starts its own run, up to 5 at once on an agent-only schedule. Requests are not queued: the response has `"skipped": "already_running"` when the limit is hit, `"skipped": "filtered_out"` when the Trigger URL's filter rejects it, and `401` for a wrong or missing secret or a paused URL.
- Full walkthrough: https://docs.paradime.io/guides/programmable-agents/run-an-agent-from-a-webhook.

## Bolt self-healing

A schedule's self-healing can start an agent when a run fails:

```yaml
self_healing:
  enabled: true
  slack_channel: '#agent-demo'
  agent_name: bolt-pipeline-healer
```

- `agent_name` must match a `.dinoai/agents/*.yml` merged on the schedule's git branch.
- `self_healing.slack_channel` must also appear in the schedule's `notifications.slack_channels`, or the deployer rejects it.
- Paradime prepends a "prior self-healing attempts" block to the agent's prompt when earlier sessions exist for the schedule. Use it for a deduplication rule in the goal: do not open a second pull request for the same error while one is open.
- Setup guide: https://docs.paradime.io/guides/orchestrate-data-pipelines/set-up-self-healing. Diagnosing a failed run by hand is the `bolt-fix-pipeline` skill.

## Pull request review

- **DinoAI Code Review** (GitHub and GitLab, no workflow file, no API key): in the Agent app, **Code review > New reviewer**, choose **Custom reviewer** and the agent. Requires Code Review to be on for the company and the Admin, Workspace Admin or Workspace Settings Admin role. An agent deployed by pull request is selectable after that pull request merges. Agent rules are in [yaml-reference.md](yaml-reference.md).
- **DinoAI GitHub Action**, when the trigger must live in your own workflow or Code Review is not on. Use one or the other on a repository, not both. The workflow from the docs:

```yaml
name: DinoAI PR review

on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]

permissions:
  contents: read
  pull-requests: write

concurrency:
  group: dinoai-review-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: paradime-io/dinoai-action@v1
        with:
          api_endpoint: ${{ secrets.PARADIME_API_ENDPOINT }}
          api_key: ${{ secrets.PARADIME_API_KEY }}
          workspace_uid: ${{ vars.PARADIME_WORKSPACE_UID }}
          agent: pr-reviewer
          # fail_on_findings: "true"   # post REQUEST_CHANGES and fail the check when there are findings
```

  `agent` takes the agent's slug. Without it, or before the agent is on the default branch, the Action runs its built-in reviewer. Other documented inputs: `instructions`, `model_family`, and a `mention` mode. All inputs: https://github.com/paradime-io/dinoai-action. Do not tell the agent to post its own review or describe another output format: the Action posts the review.

## CI or any other system, through the API

The caller needs an account API key with the **DinoAI agent API** capability, the API endpoint shown when the key was generated, and the workspace UID. Store them as secrets in the calling system: `PARADIME_API_ENDPOINT`, `PARADIME_API_SECRET`, `PARADIME_WORKSPACE_UID`. Never write them into the workflow file.

A CI step with the CLI, which exits non-zero when the run fails:

```yaml
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install "paradime-io>=6.0.0"
      - name: Run the agent
        env:
          PARADIME_API_ENDPOINT: ${{ secrets.PARADIME_API_ENDPOINT }}
          PARADIME_API_SECRET: ${{ secrets.PARADIME_API_SECRET }}
          PARADIME_WORKSPACE_UID: ${{ secrets.PARADIME_WORKSPACE_UID }}
        run: paradime dinoai --agent data-quality-checker --message "Audit the models changed in this commit"
```

The same with the SDK, when the step must pass a branch or read the answer:

```python
import os

from paradime import Paradime

paradime = Paradime(
    api_endpoint=os.environ["PARADIME_API_ENDPOINT"],
    api_secret=os.environ["PARADIME_API_SECRET"],
    workspace_uid=os.environ["PARADIME_WORKSPACE_UID"],
)
run = paradime.dinoai_agents.trigger_run_and_wait(
    agent="data-quality-checker",
    message="Audit the models changed on this branch",
    base_branch=os.environ["GITHUB_HEAD_REF"],
    timeout=1800,
)
print(run.messages[-1].content if run.messages else "(no message)")
```

- Set the CI job's own timeout above the SDK `timeout`.
- For a pull request, pass the head branch or commit as `base_branch` so the agent checks out the change.
- Without Python, POST the trigger and poll documents from [run-and-follow.md](run-and-follow.md) with any HTTP client.
- One account key can trigger runs in several workspaces by changing the workspace UID per request. Each workspace resolves the agent from its own repository.
