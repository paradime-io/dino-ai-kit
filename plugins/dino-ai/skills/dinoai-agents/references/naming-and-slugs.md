# Names, slugs and where agents live

Source: https://docs.paradime.io/products/dino-ai/programmable-agents/faq.

## What to pass as the agent

Either the name or the slug. Paradime looks the agent up by slug first, then by name, case-insensitively and not fuzzily.

| Kind of agent | Name | Slug |
| - | - | - |
| Written as YAML | The `name:` field | The same string as the name and the file name under `.dinoai/agents/` |
| Built in the app | What **Agent > Agents** shows | In the agent's URL: `/agent/builder/edit/<slug>?uuid=...`. Truncated, with a random suffix, for example `dinoai-pr-re-18cda0` |
| Created through the Administration API | `name` in the input | The `slug` you send, or one Paradime mints from the name |

- Never derive an app agent's slug from its name. Copy it from the URL, read it with `Agents.graphql`, or use the name.
- The slug is minted once and never changes. Use the slug in anything long-lived (a Bolt schedule, a CI workflow, a budget), because a rename breaks references by name.
- The DinoAI GitHub Action's `agent` input takes the slug.

## Rules for a YAML agent

- File: `.dinoai/agents/<name>.yml`. The `name:` field must equal the file name without `.yml`, or the agent refuses to run.
- Nested names work: `.dinoai/agents/team-a/pr-reviewer.yml` is referred to as `team-a/pr-reviewer`, and that whole path is what callers pass.
- The file must be on the repository's default branch. An agent that exists only on a feature branch is invisible to a run. This is deliberate: a branch cannot change the agent that acts on it, so a pull request cannot rewrite its own reviewer.
- Choose a name that will survive: lowercase words joined by hyphens, describing the job (`freshness-triage`, not `test2`). Avoid `pr-reviewer` and `dinoai-slack-bot` unless you mean their reserved behavior (see [yaml-reference.md](yaml-reference.md)).

## Rules for an Administration API slug

Lowercase letters, digits and single hyphens, at most 80 characters. Slugs reserved for Paradime's own agents are refused.

## Where agents live, and which copy wins

- **Workspace**: built in the app and deployed with **Just here**, or created through the Administration API. Live immediately, no file in the repository.
- **Repository**: YAML under `.dinoai/agents/` on the default branch, committed by hand or by the builder's **Open a pull request**.

When both exist for the same reference, the workspace copy wins and the repository is the fallback. A sync from code replaces a workspace agent that has the same slug as a file.

## One agent, several workspaces

An agent definition belongs to the repository it lives in, and a run belongs to one workspace. An account API key can trigger runs in several workspaces by naming the workspace per request, but each workspace resolves the agent from its own repository.

## "The agent could not be found"

Check in this order:

1. **The reference matches.** Compare it with the name in **Agent > Agents** or the `slug` from `Agents.graphql`. Matching ignores case but is exact otherwise.
2. **It is deployed.** An agent still in the builder, a YAML file only on a feature branch, or a builder pull request that has not merged is not visible to a run.
3. **Two agents share a name.** An ambiguous name fails, and the error names the slugs. Pass one of those.
4. **`name:` and file name disagree.** The agent refuses to run.
5. **Wrong workspace.** With an account API key, confirm the workspace UID in the request is the workspace whose repository holds the agent.

A name that resolves to nothing fails the run. It is not replaced by another agent.

## After a rename

The slug does not change, so references by slug keep working. Update every reference by name: schedules, API calls, CI workflows.
