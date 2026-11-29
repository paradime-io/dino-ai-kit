---
name: paradime-create-workspace
description: Creates a new Paradime workspace and sets it up until the Code IDE, Bolt and DinoAI agents can run - creates the workspace, connects the dbt project's git repository (deploy key, GitHub App or GitLab), sets the branches, finds or adds Bolt and agent environments, adds warehouse connections without the agent ever handling a warehouse secret, invites the first admin and the team, and reads the setup checklist to say what is left. Uses the Paradime Administration API (Enterprise plan, account API key) and walks through the Paradime app otherwise. Use when the user says "create a Paradime workspace", "set up a new workspace for the marketing team", "onboard a team to Paradime", "connect our dbt repo and Snowflake to a new workspace", "what is left to set up in this workspace", "why is Bolt not active". Not for connecting this agent to an existing account (paradime-connect), creating Bolt schedules (bolt-create-pipeline) or building agents (dinoai-agents).
license: Paradime Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# Create a Paradime workspace

A workspace holds one dbt project: its git repository, its warehouse connections (one per environment), its Bolt schedules, its DinoAI agents and its members. This skill takes "we need a workspace for X" to a workspace whose setup checklist says the Code IDE, Bolt and agents can run.

## Pick the route

| Route | When | Needs |
| - | - | - |
| **Administration API**, with the kit's scripts | The account is on the Enterprise plan and the user has an account API key with the groups below | `paradime_api.py`, Python 3.11+ |
| **The Paradime app** | Any other plan, no suitable key, or the user prefers to click | A user with the Admin, Workspace Settings Admin or Workspace Admin role. Read [references/app-route.md](references/app-route.md) |

Check the key first. `KIT` is the kit root the session hook prints as `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above this file.

```bash
python3 "$KIT/scripts/paradime_api.py" check
```

It must print `"ok": true` and `"key_type": "account"`: only an account API key (`prdm_cmp_`) can create a workspace. For the whole flow the key needs these capability groups, chosen when the key is created under **Settings → API Keys → Company**:

| Group | Capability `check` lists | For |
| - | - | - |
| Workspace admin | `workspaces:create`, `workspaces:update` | creating the workspace, setting its branches |
| Git repository admin | `git:write` | connecting the repository |
| Environment admin | `environments:write` | reading and adding environments |
| Warehouse connections admin | `connections:write` | warehouse connections |
| User access admin | `users:admin:write` | inviting people |
| Notifications admin | `notifications:read` | checking Slack (optional) |

A key keeps the groups it was created with. If one is missing, the user creates a new key with it (the `paradime-connect` skill covers storing it). A key created by an API call can never have more access than the key that created it.

`Q` below is `$KIT/skills/paradime-create-workspace/references/graphql`. Each `.graphql` file starts with comments naming its plan, capability group, header and example variables.

```bash
python3 "$KIT/scripts/paradime_api.py" graphql --no-workspace --query-file "$Q/<Name>.graphql" --variables '{...}'      # account-level
python3 "$KIT/scripts/paradime_api.py" graphql --workspace <uid> --query-file "$Q/<Name>.graphql" --variables '{...}'   # inside the workspace
```

`--no-workspace` sends no `X-Paradime-Workspace` header, which `createWorkspace`, `updateWorkspace` and `workspaces` expect. Every other call targets the new workspace with `--workspace <uid>`.

## Consent and secrets

- Every mutation in this skill changes the account: show the user the exact file and variables, and run it only after a yes. Reads need no approval.
- Inviting a person sends them an email. Show the list of addresses and roles before sending.
- The agent never asks for, reads, writes or passes on a warehouse password, private key, token or service account file, and never asks the user to paste one into the conversation. Warehouse secrets go from the user to Paradime directly: see step 6.
- This skill does not delete workspaces, environments or connections. If the user asks, point them to the app or the Administration API docs and let them run it.

## 1. Plan the workspace

Find out, from the conversation or by asking once:

- **Name**, unique in the account (case does not matter). Usually the dbt project or the team.
- **dbt version**: leave it out for the latest, or one of `supportedDbtVersions` (`ListWorkspaces.graphql` shows them on any existing workspace).
- **Repository**: provider (GitHub, GitLab, Bitbucket, Azure DevOps), the SSH URI or the GitHub App or GitLab project, and the folder holding `dbt_project.yml` if it is not the root. Who can add a deploy key to it.
- **Branches**: the default branch, and the one Bolt schedules deploy from.
- **Warehouse**: which one, and for which environments (Code IDE, Bolt production, staging, agents). Who holds the service users' credentials.
- **People**: the first admin, then the rest of the team with their roles (`ADMIN`, `DEVELOPER`, `BUSINESS`; with role-based access control also `WORKSPACE_ADMIN`, `WORKSPACE_SETTINGS_ADMIN`, `ANALYST`, `BILLING_ADMIN`, `SECURITY_ADMIN`).

List the existing workspaces (`ListWorkspaces.graphql`, `--no-workspace`) so the name does not collide, then show the plan as a short table and get a yes.

## 2. Create the workspace

`CreateWorkspace.graphql` with `{"input": {"name": "<name>"}}` (add `"dbtVersion"` if chosen), sent with `--no-workspace`. Keep the returned `uid`: every later call sends it as `--workspace <uid>`. The new workspace has no members and comes with a default Bolt environment and a default agent environment that defers to it. The calling key can reach it at once.

Sending the same input again returns the same workspace, so a retry is safe. A `CONFLICT` means a workspace with that name exists with another dbt version. `PLAN_UPGRADE_REQUIRED` means the account is not on the Enterprise plan, or has used every workspace its plan allows: switch to the app route.

## 3. Connect the repository

**Deploy key** (any provider):

1. `GitRepository.graphql` reads `deployKey.publicKey` (reading it creates the key). Give the user the public key and the exact place to add it: on GitHub, the repository's **Settings → Deploy keys**, with **Allow write access** ticked so the team can push from the Code IDE. The user, or a repository admin, adds it; the agent does not change the git host's settings.
2. After the user says it is added, `ConnectGitRepository.graphql` with `{"input": {"connection": {"deployKey": {"provider": "GITHUB", "uri": "git@github.com:org/repo.git"}}}}`, adding `"dbtProjectDir"` when the project is in a folder. The URI must be SSH (`user@host:path` or `ssh://...`).
3. The payload has a `job`. Poll `AdminJob.graphql` with `{"jobId": "<id>"}` and the same `--workspace` every 5 seconds until `status` is `SUCCEEDED` or `FAILED` (time limit 5 minutes). Then `GitRepository.graphql` should show `state: CONNECTED`.

| Job `failure.code` | Fix |
| - | - |
| `CONNECTION_TEST_FAILED` | The deploy key is not on the repository, or lacks write access |
| `VALIDATION_FAILED` | No `dbt_project.yml` at `dbtProjectDir`: correct the folder |
| `CONFLICT` | Another connect job is running, or the workspace already has another repository |

**GitHub App or GitLab connection**: `ConnectGitRepository.graphql` with `githubApp: {installationId, repositoryId}` or `gitlabApp: {baseUrl, projectId}` (numeric ids). These finish without a job. If the GitHub App is not installed, `gitRepository.githubAppInstallUrl` is the page where an organization owner installs it in a browser; the state stays `PENDING_USER_ACTION` until they do.

## 4. Set the branches

`UpdateWorkspace.graphql` with `--no-workspace` and `{"input": {"workspaceUid": "<uid>", "defaultBranch": "main", "scheduleDeploymentBranch": "main"}}`. Only the settings sent change. Changing branches reparses the Bolt schedules.

## 5. Find the environments

`ListEnvironments.graphql`. Note the slug of the default `SCHEDULER` environment and of the default `AGENT` environment: in a workspace made through the API they are generated, never `production`. Add another Bolt environment, such as staging, with `CreateEnvironment.graphql`, always with your own `slug` so a retry does not create a second one. A slug is lowercase letters and digits joined by single hyphens, and not `production`.

## 6. Add the warehouse connections

Read [references/warehouse-connections.md](references/warehouse-connections.md) before this step: scopes, adapter fields, and the three ways the secret reaches Paradime.

1. **Code IDE (`DEVELOPMENT_SHARED`)**: holds no secret, only what every developer shares (Snowflake `account` and authentication method, BigQuery location). Run `CreateWarehouseConnection.graphql` yourself after approval. Each developer adds their own credentials when they first open the Code IDE.
2. **Bolt (`SCHEDULER`, one per Bolt environment) and agents (`AGENT`)**: need a service user's secret. In this order:
   - the secret is in AWS Secrets Manager, Azure Key Vault or GCP Secret Manager, connected to Paradime: write the input with the reference in place of the value and run it yourself;
   - otherwise write a CLI config file with every setting and no secret, and give the user the `paradime admin connections create` command to run in their own terminal after they add the secret;
   - or the user adds it in the app under **Settings → Connections**.
3. Confirm with `ListWarehouseConnections.graphql`: each environment that needs one has a connection.

Paradime tests a `SCHEDULER` or `AGENT` connection before saving it. `CONNECTION_TEST_FAILED` saved nothing, and its message is the warehouse's reason: often a network allow list missing Paradime's IP, a wrong account identifier, or a role without access.

## 7. Invite the team

`InviteUser.graphql` with `{"input": {"email": "...", "accountType": "ADMIN"}}`, one call per person, first admin first. Each call sends an invitation email. `CONFLICT` means the address is already a member, a former member (reactivate them in the app) or invited. `Users.graphql` lists who is active or invited.

## 8. Read what is left

`SetupStatus.graphql` with `--no-workspace` and `{"workspaceUid": "<uid>"}`. Report:

- `isComplete`, and for each product (`codeIde`, `bolt`, `agent`) its `status` and the `missing` steps.
- Each step that is not `DONE`, with `detail`. A `PENDING_USER_ACTION` step waits for a person in a browser: give them `installUrl` (for example connecting Slack, installing the GitHub App). An API call cannot finish it.
- What finishes the remaining required steps: `SCHEDULES_DEPLOYED` and `FIRST_BOLT_RUN` are the `bolt-create-pipeline` skill (create a schedule, then run it once); `NOTIFICATIONS` is Slack connected by a company admin (`SlackConnection.graphql` gives `installUrl`) or a Microsoft Teams webhook.

Branch on `step` and `status`, never on the `detail` text.

## Report to the user

Say what exists now: the workspace name and `uid`, the repository and its state, the environments and which have connections, who was invited, and the checklist rows still open with who can close each one. Say plainly which steps you did not run (for example a connection the user still has to add with the CLI).

## Errors every call can return

| Code | Meaning |
| - | - |
| `MISSING_CAPABILITY` | The key lacks the group for this call, was not granted the workspace, or is a workspace key calling an account-level operation |
| `WORKSPACE_REQUIRED` | A workspace operation was sent without `--workspace` |
| `PLAN_UPGRADE_REQUIRED` | The plan does not include the operation: use the app route |
| `VALIDATION_FAILED` | Bad input; `extensions.field` names the field |
| `CONFLICT` | An object with the same key exists with other settings: read it, then decide with the user |
| `RATE_LIMITED` | Wait `retryAfter` seconds and send the same request again |

Every write is in the workspace's audit log with the API key as the actor. Every create is safe to send again with the same input.
