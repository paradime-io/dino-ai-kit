# Fixes built into Paradime: summaries, Fix with DinoAI, self-healing

Source: the Bolt Pipeline Agent docs (`https://docs.paradime.io/products/dino-ai/bolt-pipeline-agent/`) and the Bolt self-healing page.
DinoAI is Paradime's AI agent. These three features run inside Paradime, without this kit.

## DinoAI summary of each command

When a run completes, DinoAI writes a summary for each command: what the command did, the warnings and errors explained, and recommendations. In Bolt: open the schedule, pick the run in Run History, open Logs and Artifacts, select the command, and open the Summary tab. When a Turbo CI run fails, the summary is also posted as a comment on the GitHub pull request. The MCP tool `get_bolt_run_logs` returns these AI-generated failure summaries.

## Fix with DinoAI (manual, one click)

The user starts it; this kit cannot click it for them.

- **On the run page**: select the failed step and click Fix with DinoAI in the command toolbar. An agent session starts in the run's DinoAI tab, with the transcript, tool calls, status, credits and a reply box.
- **From Slack**: the failure notification's thread has a Fix with DinoAI button next to the error summary. Progress and the final pull request link are posted in that thread.

The agent starts with the run ID and failed command ID (it fetches the logs itself), the branch and commit the run used, and the AI failure summary. It can read the run logs, the repository at that commit, and the warehouse connection. If the schedule has a self-healing agent configured, or the workspace has exactly one agent, that agent is used; otherwise the user picks one in the tab.

It opens a pull request and never merges to the default branch. Sessions stay attached to the run: reopening the run reloads them, Fix with DinoAI again continues the current session, and New chat starts a fresh one.

Suggest it when the user is already looking at the run in Bolt or Slack, or when this session has no API key with the DinoAI agent API capability.

## Self-healing (automatic, per schedule)

When a run fails on a schedule with self-healing on, Paradime starts a DinoAI agent against the failed run without anyone clicking. The agent is prompted to review the run log and fix that run ID, and opens a pull request for review. It never merges.

Setup, per schedule:

- A programmable agent defined in `.dinoai/agents/<name>.yml` on the schedule's git branch. This is the only requirement.
- In the Bolt screen: the schedule's Self-healing section, select an Agent name; clearing it turns self-healing off.
- In YAML:

  ```yaml
  self_healing:
    enabled: true
    agent_name: bolt-pipeline-healer
    # slack_channel: '#agent-demo'   # optional
  ```

- A `slack_channel` must also be listed under the schedule's `notifications.slack_channels`, or the deploy rejects the schedule, because the agent works inside the failure notification's thread. Without a channel, the session is read in Agent Studio, tagged with the Bolt source.

What happens on a failure: the normal failure notification is posted; in the self-healing channel Paradime posts that a healing session is starting and the agent works in that thread, ending with a pull request link; other notification channels get a pointer to the healing channel. One failed run produces one healing session. If the schedule was self-healed recently, the agent is given a summary of those sessions so it does not open a duplicate pull request.

| | Fix with DinoAI | Self-healing |
| - | - | - |
| Trigger | Someone clicks the button | Automatic when the run fails |
| Configured | Nothing to configure | Per schedule, in Bolt or YAML |
| Agent | The default Bolt-fix agent, or the one picked | The programmable agent named in `self_healing.agent_name` |
| Knows about earlier attempts | No | Yes |

## What this means for this skill

- Before starting your own fix, check whether self-healing already acted: if the schedule has it on, look for an open pull request from the healing session (`list_pull_requests` with MCP, or ask the user) and review that instead of opening a second one.
- Neither feature merges the pull request, so the run is not fixed until someone merges it. Then retry or re-run as in the skill's step 5. The agent docs' feature overview says self-healing re-runs the affected pipeline; the detailed pages describe only the pull request, so confirm in the run history instead of assuming a re-run happened.
- To turn self-healing on for a schedule, that is a schedule change: use the `bolt-create-pipeline` skill's YAML reference and get the user's approval.
