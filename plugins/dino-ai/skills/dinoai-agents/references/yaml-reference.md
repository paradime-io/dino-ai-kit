# Agent YAML reference

Source: https://docs.paradime.io/products/dino-ai/programmable-agents/yaml-configuration. One file defines one agent. Write only these keys.

## Fields

| Field | Required | Meaning |
| - | - | - |
| `name` | Yes | Unique identifier. Must match the file name without `.yml`. |
| `version` | Yes | Schema version. Currently `1`. |
| `role` | Yes | What the agent is. Injected into the system prompt each turn. |
| `goal` | Yes | What the agent is trying to achieve. |
| `backstory` | Yes | How the agent approaches problems. |
| `tools.mode` | If `tools` is present | `allowlist` or `denylist`. |
| `tools.list` | If `tools` is present | Tool ids to allow or deny. See [tools.md](tools.md). |
| `slack.channel` | No | Channel the agent posts to. Needs the Slack integration and the Paradime bot invited to the channel (`/invite @Paradime`). |
| `slack.answer_in` | No | `thread` (default) or `channel`. |
| `slack.updates` | No | `all` (default) or `final`. |
| `agents_squad` | No | Names of agents this one may start with `invoke_agent`. |
| `git_writes` | No | `comment`, `edit`, `approve`, `merge`, each `true` or `false`. |
| `model_family` | No | Model family slug. Omit for the workspace default. |
| `fallback` | No | `none` is the only value. |
| `environment` | No | Slug of the Agent environment. Omit for the workspace default. |

Without a `tools` block the agent has every tool. The docs recommend an allowlist for production agents.

The separate `mcpTools` block is deprecated. Do not write it. If an existing agent has one, it still limits that agent's MCP tools on top of `tools`.

## Writing role, goal and backstory

- `role`: who the agent is, in one line or two.
- `goal`: what a successful run produces. Put the numbered procedure, the output shape and the stop condition here.
- `backstory`: standing instructions for every run: working style, what it must never do, what to do when unsure.
- The task for one run does not belong in the YAML. It is the `message` sent at trigger time. When a run has only `agent` and no `message`, it starts from role, goal and backstory alone.
- Runs from the API, a Bolt schedule, self-healing, or another agent are unattended: the agent never enters plan mode to wait for approval and never asks a clarifying question. It makes the most faithful assumption, says which one, and carries on. Write the goal so the safe assumption is obvious, and say when to stop instead of acting.
- Runs from Slack, Microsoft Teams, the app and MCP clients are attended: the agent may ask a question or wait for plan approval.
- Every run is told the warehouse dialect and where the dbt project sits in the repository. Do not spend instructions on either.

## Slack output

With `slack.channel` set:

- `answer_in: thread` (default): the run opens a thread with a "Starting agent" message and answers there.
- `answer_in: channel`: no starter message. The agent's first message is posted to the channel and later ones go into its thread. For agents whose answer is the news, such as a daily report.
- `updates: all` (default): the agent posts progress as it works.
- `updates: final`: one "Working on it" status, then only the last message of the turn. Questions, approval requests, and notices that a run failed or stopped still post.

Without a channel the agent replies wherever it was invoked: the Bolt run log, the API session, or the chat. `find_slack_thread` and `attach_session_to_slack_thread` work only in the agent's own channels (`slack.channel` and the channel its session is bound to); an agent with neither can use them in any channel the Paradime bot is in.

A run can also be routed to one existing Slack thread at trigger time. See [run-and-follow.md](run-and-follow.md).

## Merge and pull request writes

`git_writes` governs what the agent may do on GitLab merge requests and GitHub pull requests from its terminal (`gh`, `glab`) and with the GitLab merge request tools.

| Key | YAML default | Allows |
| - | - | - |
| `comment` | `true` | Post comments: `gh pr comment`, `gh pr review` without `--approve`, `glab mr note`, `comment_on_gitlab_merge_request` |
| `edit` | `true` | Update, close, reopen, rebase or delete: `gh pr edit`, `gh pr close`, `gh pr update-branch`, `glab mr update`, `glab mr rebase`, `update_gitlab_merge_request` |
| `approve` | `false` | Approve or revoke an approval: `gh pr review --approve`, `glab mr approve`, `glab mr revoke` |
| `merge` | `false` | Merge: `gh pr merge`, `glab mr merge` |

- The defaults apply to every agent, including one with no `git_writes` block. Set only the keys you change.
- A refused command tells the agent to put its answer in its final message instead.
- `gh api` and `glab api` calls count as the write they make. A write Paradime cannot classify, such as a GraphQL mutation, needs all four keys on.
- `gh issue comment` and `gh issue edit` count too.
- Opening a merge or pull request and pushing commits are not governed by `git_writes`. To stop an agent opening pull requests, withhold `run_terminal_command`.
- Through the Administration API the same permissions are `spec.gitWrites`, and there each is `false` by default. See [admin-api.md](admin-api.md).

## Model family

A model family is a named set of three models: one for the agent's main work, one for its sub-agents, one for planning. Slugs from https://docs.paradime.io/products/dino-ai/supported-models:

| Family | Slug | Main work | Sub-agents | Planning |
| - | - | - | - | - |
| OpenAI (default) | `openai-standard` | GPT-6.1 Sol | GPT-6 Luna | GPT-6.1 Sol |
| OpenAI Premium | `openai-premium` | GPT-6 Astra | GPT-6 Astra | GPT-6 Astra |
| Anthropic | `anthropic` | Opus 5.5 | Haiku 5.5 | Opus 5.5 |
| Google | `google` | Gemini 4 Argon | Gemini 3.8 Flash | Gemini 4 Argon |
| Grok | `xai` | Grok 4.7 (Preview) | Grok 4.7 (Preview) | Grok 4.7 (Preview) |
| DeepSeek | `deepseek` | DeepSeek V4 Pro | DeepSeek V4.1 Flash | DeepSeek V4 Pro |
| Kimi | `kimi` | Kimi K3 | Kimi K2.7 Code | Kimi K3 |
| Fast | `fast` | Gemini 3.8 Flash | Gemini 3.8 Flash | Sonnet 5.5 |
| Deep | `deep` | Opus 5.5 | Opus 5.5 | Opus 5.5 |

- The lineup changes as providers release and retire models. The agent builder's **Model** section shows the current families: check it, or the docs page, before pinning one.
- Omit `model_family` to follow the workspace default as the lineup changes. Pin one only for a reason: cost (`fast`), depth (`deep`), or a provider requirement.
- A YAML file that names an unknown slug still runs, on the default family, and the agent builder warns about it. Saving through the builder or the Administration API refuses an unknown slug.
- The family is resolved when a session starts. Editing the agent does not move a run in flight.
- `fallback: none` keeps the agent on its own family's models: when a model fails after retries, the call fails instead of moving to a fallback model.
- Each model bills at its own DinoAI credit rate. Cost tiers follow credits per output token of the family's main model: Economy under 1, Standard 1 to 5, Premium over 5.

## Environment and warehouse connection

An Agent environment carries a warehouse connection, a dbt version and a partial parsing setting. It decides what the agent connects to, what it runs dbt with, and which connection its SQL tools use.

- Omit `environment` to use the workspace's default Agent environment.
- Pin a named environment to hold one agent on another dbt version or on a warehouse role scoped for agent work.
- An unknown slug fails the session at startup. It does not fall back.
- The environment is resolved before the runtime starts and stays for the whole session.
- Environments are managed under **Settings > Environments > Agent**. To read the slugs through the API, see [admin-api.md](admin-api.md) (Enterprise plan). Otherwise ask the user for the slug shown in the app.

## Files in the repository that steer every agent

Read automatically at the start of every session, for Copilot and agents alike. Check what the repository already has before writing a long backstory, and do not repeat it.

- `.dinorules` at the repository root: project standards in free text.
- `CLAUDE.md` and `AGENTS.md`, at the root or alongside part of the project. `AGENTS.md` is also read at any depth under `.agents/`.
- Cursor rules: `.cursorrules`, and `.md` or `.mdc` files under `.cursor/rules/`.
- Skills: folders holding a `SKILL.md` with `name` and `description` frontmatter, discovered from `.claude/skills/`, `.agents/skills/`, `.cortex/skills/`, `.codex/skills/`, `.cursor/skills/`, `.github/skills/`, `.agent/skills/`, `.kiro/skills/`, `skills/`, or a root `SKILL.md`, in that order. Names must be unique: the first wins. An agent loads a skill with `load_skill_instructions`. The Skills page says to add that id to an allowlist; the Tools Reference lists it as always available. Listing it is safe either way.
- `.dinoprompts` is Copilot-only and does not reach agents.

Reusable procedure belongs in a repository skill or `.dinorules`, where every agent gets it. The agent's own YAML holds what is specific to that agent.

## Two reserved names

- `dinoai-slack-bot`: `.dinoai/agents/dinoai-slack-bot.yml` customizes the agent that answers `@Paradime` mentions and direct messages in Slack. Without the file, the default assistant answers with all tools.
- `pr-reviewer`: a workspace agent with this name replaces Paradime's built-in reviewer for every DinoAI Code Review reviewer that uses the **DinoAI reviewer** option. Give a custom reviewer another name unless that is intended.

## Agents used as pull request reviewers

A custom reviewer in DinoAI Code Review is an ordinary agent, read from the default branch.

- Write role, goal and backstory about what to look for, not how to post. Paradime sends one message with the pull request, a diffstat, earlier findings and the output format (a fenced `dinoai-findings` block), and posts the review itself.
- State the scope in the goal or backstory, for example "Only review changes under `models/marts/`". The default scope is the dbt project's SQL, YAML, Python, CSV seeds and Jinja.
- The agent must not post to the pull request or approve it. Set `git_writes.comment` and `git_writes.edit` to `false` and leave `approve` and `merge` off.
- A review session has no Paradime user behind it, so tools that trigger or retry Bolt runs are refused.
- Leave `slack` out, or every review is mirrored into a thread.
- Full contract: https://docs.paradime.io/products/dino-ai/code-review/custom-reviewers.
