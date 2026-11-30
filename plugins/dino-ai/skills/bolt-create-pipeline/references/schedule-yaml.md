# Bolt schedules as YAML

Source: the Paradime docs pages Schedules as Code, Configuration Reference, JSON Schema, The .bolt/ Folder and Deploying from a Custom Branch
(`https://docs.paradime.io/products/bolt/creating-schedules/schedules-as-code/...`). The JSON Schema page is the authority for types; fetch it with
`curl -sL https://docs.paradime.io/products/bolt/creating-schedules/schedules-as-code/json-schema-bolt-schedules.md` when a field below is not enough.

## Where the files live

- `.bolt/` folder next to `dbt_project.yml`: every `.yaml` or `.yml` file at any depth is a schedule file. No entry-point file, no imports, no templating between files.
- `paradime_schedules.yml` next to `dbt_project.yml`: the older single file, still supported.
- Both present: Paradime merges them. Neither present: no YAML schedules are deployed.
- Each file is a YAML mapping with one key, `schedules:`, holding a list. An empty file is skipped.
- A schedule is one object in one file. Its `name` must be unique across every file; a duplicate fails the deploy with a message naming both files.

## Fields of one schedule

Required by the JSON schema: `name`, `schedule`, `environment`, `commands`, `owner_email`.

| Key | Type | Rule |
| - | - | - |
| `name` | string | Label shown in Bolt. Unique across all schedule files. |
| `slug` | string | Lowercase letters, numbers, single hyphens; starts and ends with a letter or number; 80 characters or fewer; unique in the workspace. Set before the first deploy and never change: a changed slug deploys as a new schedule. |
| `description` | string | Optional. |
| `owner_email` | string | Required. |
| `environment` | string | Slug of a Bolt environment. `production` is the default environment's slug in existing workspaces. |
| `git_branch` | string | Branch the run checks out. |
| `schedule` | string | Cron expression, or `'OFF'`. In day-of-week, `0` and `7` both mean Sunday. |
| `timezone` | string | Defaults to UTC. Must be in the schema's timezone enum (IANA names such as `Europe/London`). |
| `commands` | list | Each entry is a string, or an object with exactly `command` and `continue_on_error`. |
| `continue_on_error` | boolean | Default `false`: a failed command skips the rest. `true` keeps going; the run still reports failed. A per-command value overrides it. |
| `suspended` | boolean | Default `false`. `true` deploys the schedule paused. |
| `sla_minutes` | integer, 1 or more | An `sla` alert fires while a run is still going past this many minutes. The docs recommend 30 or more. |
| `notifications` | object | `emails` (`address`, `events`), `slack_channels` and `microsoft_teams` (`channel`, `events`, optional `template_slug`). `events`: at least one of `passed`, `failed`, `sla`. |
| `self_healing` | object | `enabled` (required), `agent_name` (required when enabled; an agent in `.dinoai/agents/<name>.yml`), `slack_channel` (optional). |
| `env_overrides` | list | `key` matches `^[a-zA-Z_][a-zA-Z0-9_]*$`; `value` has no whitespace and may be `${BOLT_VAR}`. Applies to this schedule's commands only and wins over a Bolt-level variable of the same name. An invalid entry, or a reference to a missing variable, is dropped with a warning and the schedule still deploys. |
| `deferred_schedule` | object | `enabled` (required), then exactly one of `deferred_schedule_slug` or `defer_environment_slug`, and `successful_run_only`. |
| `integrations` | object | `incident_io`, `pagerduty`, `datadog`, `new_relic` lists. Copy the shape from the configuration reference. |
| `hightouch` | object | `enabled`, `sync_on` (`passed`, `failed`), `slugs`. All three required. |

Old keys still accepted but marked deprecated or legacy in the schema: `display_name`, `slack_notify`, `slack_on`, `email_notify`, `email_on`, `deferred_schedule_name`, `deferred_manifest_schedule`, `schedule_trigger.schedule_name`. Do not write them in new schedules.

## Triggers

Scheduled:

```yaml
schedule: '0 */2 * * *'
timezone: UTC
```

After another schedule (`"on"` defaults to `[passed]`; keep the quotes, because a Paradime CLI older than 6.9.0 reads a bare `on` as `true` and rejects the file):

```yaml
schedule: 'OFF'
run_after:
  schedule: daily-run-e4f5g6     # slug or name of the other schedule
  "on": [passed, failed]
  workspace: data-platform       # optional, defaults to this workspace
```

`schedule_trigger` (`enabled`, `schedule_slug`, `workspace_name`, `trigger_on`) is the older form of the same trigger. A schedule has one of the two, never both. The other schedule must be deployed; the deploy checks this only inside the same workspace. Two limits from the trigger docs: a parent run on a branch or commit other than the parent schedule's own does not start this schedule, and a Turbo CI run never starts schedules that run after it.

On merge (needs the Paradime GitHub App or the GitLab connection; runs only when the pull request's target branch is exactly `git_branch`):

```yaml
schedule: 'OFF'
trigger_on_merge: true
concurrency: queue      # optional. parallel (default) or queue; queue only with trigger_on_merge: true
```

Incoming webhook (declares the trigger only; the URL and its secret are created in Bolt after the deploy, and may sit next to a cron):

```yaml
schedule: 'OFF'
trigger_on_webhook: true
```

Turbo CI (on pull request opened):

```yaml
schedule: 'OFF'
turbo_ci:
  enabled: true
  deferred_schedule_slug: daily-run-e4f5g6   # or defer_environment_slug: production
  successful_run_only: true
```

Manual or API only: `schedule: 'OFF'` and no trigger key.

## Commands

- Commands run in order. Bolt runs `git clone` and `dbt deps` itself at the start of every run.
- `--target <name>` on a dbt command runs against a connection other than the environment's default.
- `$NAME` in a command is replaced with a Bolt environment variable at run time. It needs a space before it: `dbt run --select $NAME`.
- Even after a failed command: a command that selects `source_status:fresher` still runs after a failed `dbt source freshness`, and Elementary (`edr`) and Monte Carlo commands always run.
- Non-dbt command types (Python scripts, Fivetran or Airbyte syncs, BI refreshes, DinoAI agents, and others) each have a docs page under `https://docs.paradime.io/products/bolt/creating-schedules/command-settings/`. Read the page for the command before writing it.

## Rules to check when `paradime bolt verify` is not available

1. The file parses as YAML and the top level is a mapping with `schedules:`.
2. Every schedule has `name`, `schedule`, `environment`, `commands`, `owner_email`.
3. `name` and `slug` are not used by any schedule found in step 2 of the skill, in any file or workspace listing.
4. `slug` matches the slug rule above.
5. `schedule` is a valid 5-field cron or `'OFF'`; `timezone` is an IANA name.
6. `environment` is the slug of a Bolt environment, not its display name.
7. Not both `run_after` and `schedule_trigger`. `concurrency: queue` only with `trigger_on_merge: true`.
8. `turbo_ci` and `deferred_schedule` each name exactly one defer target.
9. Each notification entry has at least one event from `passed`, `failed`, `sla`.
10. `self_healing.enabled: true` has an `agent_name`; a `self_healing.slack_channel` is also listed under `notifications.slack_channels`.
11. Each command object has only `command` and `continue_on_error`.

## `paradime bolt verify`

`paradime bolt verify --path <file or project folder>` (default `.`). It needs API credentials. It validates, then for each schedule without a slug asks Paradime to mint one, writes the `slug` line into the file, and updates references from other schedules. Minted slugs are random, so commit the rewritten files. Writing the slug yourself first means nothing is minted. `paradime schedule verify` is the deprecated name and works only in the Paradime Code IDE terminal.

## Deploy

- Paradime reads schedule files from the **deploy branch**: the repository's default branch, or a custom branch chosen in Bolt under Branch Deployment Settings. The custom branch must already exist. Commits on other branches are ignored.
- Refresh: automatic every 10 minutes; **Parse Schedules** in Bolt for an immediate refresh; or the Administration API `deployBoltSchedules` mutation (see `api-create.md`).
- Changing or disabling the custom branch undeploys the schedules read from the previous branch.
- If the deploy branch no longer exists, the deploy fails and Bolt stops the YAML schedules until a later deploy succeeds.
- A YAML schedule cannot be paused, changed or deleted through the API or CLI. Edit or remove it in the repository (`suspended: true` pauses it) and deploy.
- The Bolt screen can also edit schedule YAML and commit it to the deploy branch, and its Deploy button can open a pull request (GitHub App) or merge request (GitLab) or download the YAML.
