---
name: bolt-create-pipeline
description: Creates a Paradime Bolt pipeline, which Paradime calls a schedule - a named list of dbt and other commands that Bolt, Paradime's orchestrator, runs on a cron, on merge, after another schedule, from a webhook, or on demand. Gathers what should run and when, checks existing schedules so names and slugs do not collide, drafts the schedule as YAML in the dbt repository (paradime_schedules.yml or the .bolt folder) or as an API call, validates it, shows it to the user, creates it only after approval, then confirms it is deployed. Use when the user says "create a Bolt schedule", "schedule dbt to run every night", "add a pipeline", "run this model hourly", "set up a production job", "run dbt on merge", "schedules as code", "paradime_schedules.yml", "add notifications or self-healing to a new schedule". Not for diagnosing or retrying a failed run (bolt-fix-pipeline), reporting what is running or failing (bolt-pipeline-status), or connecting credentials (paradime-setup).
license: Paradime DinoAI Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# Create a Bolt pipeline

Bolt is Paradime's orchestrator: it runs dbt and other commands in the cloud. A pipeline in Bolt is a **schedule**: a name, a list of commands, a Bolt environment (which decides the warehouse connection), a git branch, and a trigger. Every schedule has a **slug**, the identifier the API, CLI and other schedules use; the name is only a label.

## Connect to Paradime

Use the first backend this session has. Never ask for warehouse credentials: Paradime holds the connection.

1. **Paradime MCP tools** (`list_bolt_schedules`, `read_file`, `search_files_and_directories`, `ripgrep_search`, `create_pull_request`, under any server name): call them directly.
2. **Paradime API**: run the kit scripts. `KIT` is the kit root the session hook prints as `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above this file. `python3 "$KIT/scripts/paradime_api.py" check` must print `"ok": true`. Listing needs `bolt:schedules:list` in its `capabilities`; creating needs a key made with the **Bolt admin** or **Bolt schedules admin** capability group.
3. Neither works: stop and use the `paradime-setup` skill.

`Q` below is `$KIT/skills/bolt-create-pipeline/references/graphql`. Run a file with
`python3 "$KIT/scripts/paradime_api.py" graphql --query-file "$Q/<Name>.graphql" --variables '{...}'`.

**What the MCP tools cannot do.** They cannot create, edit or deploy a schedule, cannot write a file to the repository, and `list_bolt_schedules` lists active schedules only. With MCP alone, use it to inspect, then create through one of: the API scripts, a YAML file the user commits, or a DinoAI agent that commits the file and opens a pull request (`dinoai-agents` skill).

## 1. Find out what to create

Ask only for what the request and the repository do not already answer.

| Question | Becomes | Notes |
| - | - | - |
| What should run? | `commands` | In order. `dbt deps` runs automatically at the start of every run; leave it out. |
| When? | trigger | One of the six types below. |
| Which Bolt environment? | `environment` | A Bolt environment **slug**, such as `production`. It decides the warehouse connection. |
| Which branch? | `git_branch` | Usually the repository's default branch. |
| Who owns it? | `owner_email` | Required. |
| Who is told, about what? | `notifications`, `sla_minutes` | Email, Slack or Microsoft Teams; events `passed`, `failed`, `sla`. Slack and Teams need their integration connected. |
| Should failures be auto-fixed? | `self_healing` | A DinoAI agent diagnoses a failed run and opens a pull request. Needs an agent file `.dinoai/agents/<name>.yml` on the schedule's branch. |
| Stop or continue when a command fails? | `continue_on_error` | Default: a failure skips the remaining commands. |

Trigger types, from the Bolt docs:

| Type | Runs | YAML |
| - | - | - |
| Scheduled | On a cron, in a timezone (default UTC) | `schedule: '0 6 * * *'`, `timezone` |
| On run completion | After another schedule passes, fails, or either; can be in another workspace | `schedule: 'OFF'` + `run_after` |
| On merge | When a pull request merges into `git_branch`. Needs the Paradime GitHub App or GitLab connection | `schedule: 'OFF'` + `trigger_on_merge: true` |
| Turbo CI | When a pull request is opened, building changed models | `schedule: 'OFF'` + `turbo_ci` |
| Incoming webhook | When a tool POSTs to one of the schedule's Trigger URLs | `trigger_on_webhook: true`; create the URL in Bolt after deploying |
| Off | Only manually or through the API | `schedule: 'OFF'` |

Turn a plain-language time ("every weekday at 7am London") into a 5-field cron plus a timezone and say both back to the user. dbt, Elementary, Lightdash and MetricFlow commands need a warehouse connection on the environment; without one the schedule does not deploy.

## 2. Inspect what exists

Do this before drafting, so the new name and slug are unique and `run_after` or deferral points at a real slug.

- **MCP**: call `list_bolt_schedules` (slug, display name, cron, timezone, environment, branch, owner, commands).
- **API**: `ListBoltSchedules.graphql` with `{"offset":0,"limit":100,"showInactive":false}`; page with `offset` until you have `totalCount`. Then once more with `"showInactive":true`: a slug a deleted schedule held cannot be reused.
- **Other workspaces** (for `run_after` across workspaces): `ListAllScheduleNames.graphql`, no variables.
- **In the repository**: look for `.bolt/**/*.yaml`, `.bolt/**/*.yml` and `paradime_schedules.yml` next to `dbt_project.yml` (locally, or with `search_files_and_directories` and `read_file`). Schedules merged but not yet deployed exist only there.
- **Environment slugs**: `ListEnvironments.graphql` with `{"type":"SCHEDULER"}` needs the Environment admin capability group. Without it, reuse the `environment` of an existing schedule or ask the user to read the slug in Settings > Environments.

Each listed schedule has `source`: `yaml` or `ui`. Follow what the workspace already does.

## 3. Choose the route

| Route | Use when | Result |
| - | - | - |
| **YAML in the repository** | The repository already has schedule files, or the team wants changes reviewed in a pull request | A `yaml` schedule. Changed and removed only in the repository. |
| **API** | No schedule files, no repository access, or the user wants it live now | A `ui` schedule, the same as one built in the Bolt screen. Can be paused, changed and deleted through the API. |

If the user has no preference, match the existing schedules' `source`.

## 4. Draft

**YAML**: start from [assets/paradime_schedules.template.yml](assets/paradime_schedules.template.yml), delete what does not apply, and put the schedule in the file the team already uses, or a new `.bolt/<area>/<name>.yaml`. Write the `slug` yourself (lowercase letters, numbers, single hyphens, 80 characters or fewer) so that validation has nothing to mint. Read [references/schedule-yaml.md](references/schedule-yaml.md) when you need a field's rules, a trigger's exact keys, or the deploy rules.

**API**: build the `schedule` input object. Read [references/api-create.md](references/api-create.md) for the input fields the docs show, the two mutations, and the error codes.

## 5. Validate

- **YAML, with the Paradime CLI** (`pip install paradime-io`, Python 3.11+, credentials from `paradime login` or the `PARADIME_` environment variables): from the dbt project folder run `paradime bolt verify --path .`. It checks the format, the cron and timezone, and that referenced schedules and environments exist. It also rewrites the files in place to add a slug to any schedule without one, minting it through the API, so tell the user before running it and review the diff after.
- **YAML, without the CLI**: check the draft against the rules list in `references/schedule-yaml.md`. The deploy validates again and reports the error.
- **API**: there is no dry run. Check the input against `references/api-create.md`; the mutation rejects invalid input with `VALIDATION_FAILED`.

## 6. Show the user and get approval

Show, exactly as it will be sent: the full YAML and its file path and branch, or the mutation name and the complete variables JSON. Add one line in plain words: what runs, when (cron and timezone), in which environment, on which branch, who is notified. Say what happens after approval (a commit and a pull request, or a live schedule that starts running on its trigger). Wait for a clear yes. A new schedule spends warehouse compute on every run, so do not create on an assumed yes.

## 7. Create

**YAML**

1. Commit the file on a new branch and open a pull request into the deploy branch. Commit and push only when the user has told you to. Without a local checkout, hand the approved file to a DinoAI agent (`python3 "$KIT/scripts/dino_agent.py" run --message "..."`, or the MCP agent-session tools) and ask it to add the file unchanged and open a pull request.
2. The schedule exists only once the change is on the deploy branch: the repository's default branch, or the custom branch set in Bolt under Branch Deployment Settings.
3. After the merge Paradime picks it up within 10 minutes. To deploy now, the user clicks **Parse Schedules** in Bolt, or, with a Bolt admin key and the user's approval, run `DeploySchedules.graphql` with `{"input":{"branch":"<deploy branch>"}}` and poll `DeployJob.graphql` with `{"jobId":"<id>"}` every few seconds until `status` is `SUCCEEDED` or `FAILED`.

**API**: run `CreateSchedule.graphql` (the Administration API mutation `createBoltScheduleDefinition`) with the approved variables. Send your own `slug` so a repeated call returns the same schedule instead of creating a second one.

## 8. Confirm it exists

- Run `BoltScheduleName.graphql` with `{"slug":"<slug>"}`, or find the slug in `ListBoltSchedules.graphql` or `list_bolt_schedules`. Check `schedule`, `commands` and `source` match the draft.
- For a deploy job, read `result.schedules`: a schedule with a `failureReason` was not deployed even though the job succeeded.
- A schedule is not triggerable for about 10 seconds after an API create. Offer a first run only if the user asks; triggering is a separate approval.
- For a webhook trigger, tell the user to create the Trigger URL in the schedule's Trigger URLs card; the secret is shown once.

Report the slug, the route used, and where the schedule appears in Bolt.

## When it fails

| Symptom | Cause | Do |
| - | - | - |
| `CONFLICT` on create | The slug belongs to a YAML schedule, a deleted schedule, or a schedule with other settings | Pick a new slug; show the user the change |
| `VALIDATION_FAILED` on create | Invalid slug, both or neither of `commands` and `commandConfigs`, or `environment` is not a Bolt environment | Fix the field named in `extensions.field` |
| `MISSING_CAPABILITY` | The key lacks the capability group | Ask for a key with Bolt admin, or switch to the YAML route |
| Deploy job `FAILED`, `VALIDATION_FAILED` | A YAML error; `failure.reason` names it | Fix the file, merge, deploy again |
| `schedule_trigger references schedule '...', which is not one of your schedule names` | `run_after` names a schedule that is not deployed in this workspace | Correct the slug and deploy again |
| `self_healing.slack_channel '...' must also appear in notifications.slack_channels` | Self-healing channel not in the notifications list | Add the channel there, or drop `slack_channel` |
| Schedule missing 10 minutes after merge | The change is not on the deploy branch, or the file is outside `.bolt/` and is not `paradime_schedules.yml` | Check the deploy branch and file path |
| Duplicate name error naming two files | The `name` exists in another schedule file | Rename; names are unique across all files |
