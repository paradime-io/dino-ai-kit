# Creating and deploying Bolt schedules through the API

Sources: Bolt API reference (`https://docs.paradime.io/developers/graphql-api/api-reference/bolt-api`), Administration API: Bolt
(`https://docs.paradime.io/developers/graphql-api/admin-api/bolt`) and Administration API: Conventions. The endpoint does not answer
introspection, so field shapes come from those pages and from `https://docs.paradime.io/graphql-reference/`.

`Q` is this skill's `references/graphql` folder. Every mutation here runs only after the user approved the exact variables.

## Which mutation

| File | Operation | Capability group | Notes |
| - | - | - | - |
| `CreateSchedule.graphql` | `createBoltScheduleDefinition` (Administration API) | Bolt admin, or the older Bolt schedules admin | Preferred by the docs for new code: takes your slug, is safe to repeat, returns the stored schedule, errors carry a code. Available on every plan. |
| `CreateBoltSchedule.graphql` | `createBoltSchedule` (Bolt API) | Bolt schedules admin | Older. Paradime mints the slug; every call creates another schedule. Listed under the Paradime Bolt plan. |
| `DeploySchedules.graphql` | `deployBoltSchedules` | Bolt admin | Deploys the YAML schedules from the deploy branch as a background job. |
| `DeployJob.graphql` | `adminJob` | None of its own | Only the key that started the job can read it, in the same workspace. |
| `Schedules.graphql` | `workspace { boltSchedules }` | Bolt admin, Bolt schedules admin or Bolt schedules metadata viewer | Lists schedules made in Bolt or through the API, with `isSuspended`. Does not list YAML schedules. |
| `ListEnvironments.graphql` | `workspace { environments }` | Environment admin | `type` is `SCHEDULER` for Bolt environments, `AGENT` for agent environments. |

A key keeps the capabilities it was created with. To add one, the user creates a new key in Settings > API Keys.

## Variables for `CreateSchedule.graphql`

```json
{
  "input": {
    "slug": "nightly-build",
    "schedule": {
      "name": "Nightly build",
      "schedule": "0 2 * * *",
      "environment": "production",
      "commands": ["dbt build"],
      "ownerEmail": "data-team@example.com",
      "description": "Builds the production project every night."
    }
  }
}
```

- With a `slug`, the same input sent again returns the same schedule; the same slug with other settings is a `CONFLICT`. Without a `slug`, Paradime mints one and each call creates another schedule.
- Slug: lowercase letters and digits in groups joined by single hyphens, 80 characters at most. It never changes. A slug held by a YAML schedule or by a deleted schedule cannot be used.
- Paradime deploys the schedule in the background after the call returns.

`CreateBoltSchedule.graphql` takes the same `schedule` object as `{"schedule": {...}}` with no slug, and returns `ok`, `slug`, `name`.

## The `schedule` input (`BoltScheduleInput`)

Both mutations take the same input. Fields the docs show:

| Field | Type | Notes |
| - | - | - |
| `name` | string | Required. |
| `schedule` | string | Required. Cron expression or `"OFF"`. |
| `environment` | string | Required. Slug of a Bolt environment. |
| `commands` | list of strings | Exactly one of `commands` and `commandConfigs`. |
| `commandConfigs` | list of `{command, continueOnError}` | Per-command failure handling. `continueOnError: null` inherits the schedule default. |
| `continueOnError` | boolean | Leaving it out sets `false`. |
| `gitBranch`, `description`, `timezone`, `ownerEmail` | string | Optional. |
| `suspended` | boolean | Leaving it out sets `false`. |
| `slaSeconds` | integer | Seconds, where YAML uses `sla_minutes`. |
| `triggerOnMerge` | boolean | On-merge trigger. |
| `triggerOnWebhook` | boolean | Lets Trigger URLs start the schedule; use with `"schedule": "OFF"` for no time-based runs. |
| `notifications` | object | `slackNotifications` and `emailNotifications`, each a list of `{"channel": "...", "events": ["failed", "passed"]}`. For email, `channel` is the address. |
| `selfHealing` | object | The docs example shows `{"enabled": true, "slackChannel": "#data-alerts"}`. |
| `envVars` | list | `{"key": "DBT_TARGET", "value": "prod"}`. |

The docs say the input also has nested objects for third-party incident integrations, Turbo CI and deferred-schedule configuration, and parent-schedule triggers (run after another schedule), but show no example of their shape. For a schedule that needs one of those, either use the YAML route, where every key is documented, or read the `BoltScheduleInput` type at `https://docs.paradime.io/graphql-reference/` before writing the variables. Where `paradime-io` is installed, `paradime.bolt.create_schedule(...)` takes typed inputs for them (`turbo_ci`, `deferred_schedule`, `schedule_trigger`, `integrations`).

Example with the documented nested objects:

```json
{
  "input": {
    "slug": "nightly-build",
    "schedule": {
      "name": "Nightly build",
      "schedule": "0 1 * * *",
      "environment": "production",
      "commands": ["dbt build"],
      "gitBranch": "main",
      "description": "Nightly run of the production warehouse build.",
      "timezone": "UTC",
      "notifications": {
        "slackNotifications": [{"channel": "#data-alerts", "events": ["failed"]}],
        "emailNotifications": [{"channel": "ops@example.com", "events": ["failed", "passed"]}]
      },
      "selfHealing": {"enabled": true, "slackChannel": "#data-alerts"},
      "envVars": [{"key": "DBT_TARGET", "value": "prod"}]
    }
  }
}
```

## Deploy YAML schedules as a job

1. `DeploySchedules.graphql` with `{"input": {"branch": "main"}}`. `branch` is a check: if the workspace deploys from another branch the call fails with `VALIDATION_FAILED` before anything starts.
2. Poll `DeployJob.graphql` with `{"jobId": "<job.id>"}` every few seconds. `QUEUED` and `RUNNING` mean not finished. Each poll counts against the key's read budget.
3. `SUCCEEDED`: `result.schedules` lists every schedule the deploy read, YAML and UI. A schedule with a `failureReason` was not deployed (for example, no warehouse connection on its environment) even though the job succeeded.
4. `FAILED`: `failure.code` is `VALIDATION_FAILED` when the YAML has an error (`failure.reason` gives it), or `INTERNAL` when the deploy did not finish within 15 minutes or failed unexpectedly.

The deploy covers every YAML schedule on the deploy branch, not only the new one. Say so when asking for approval.

## Errors

Administration API errors come in the top-level `errors` array with a code in `extensions.code`, and `extensions.field` for an input error. Branch on the code, not the message. `paradime_api.py` prints the `errors` array and exits with code 4.

| Code | Meaning here |
| - | - |
| `CONFLICT` | The slug belongs to a YAML schedule, was used by a deleted schedule, or belongs to a schedule with other settings. |
| `VALIDATION_FAILED` | Invalid slug; both or neither of `commands` and `commandConfigs`; an invalid schedule, for example `environment` is not a Bolt environment; `branch` is not the deploy branch. |
| `NOT_FOUND` | No schedule has the slug, or the job belongs to another key or workspace. |
| `MISSING_CAPABILITY` | The key lacks the capability group, or was not granted the workspace. |
| `WORKSPACE_REQUIRED` | An account API key was used without a workspace: set `PARADIME_WORKSPACE_UID` or pass `--workspace`. |
| `RATE_LIMITED` | Over 300 mutations or 1,200 queries a minute for the key. Wait `retryAfter` seconds; the refused request did not run. |
| `PLAN_UPGRADE_REQUIRED` | The plan does not include the operation. |

## After creating

- `updateBoltScheduleDefinition` replaces a schedule's settings: every setting left out is cleared, except `suspended`, `continueOnError` and `envVars`. Reads do not return every setting (not `notifications`, for example), so keep the full approved input and reuse it for any later change.
- Changing, pausing or deleting an existing schedule is outside this skill's create flow; do it only on an explicit request, with the same show-then-approve step.
