# Create a workspace in the Paradime app

Sources: the guides "Create a workspace" and "Getting started with your Paradime workspace", and the page "Roles and permissions".

Use this route when the account is not on the Enterprise plan (`createWorkspace` fails with `PLAN_UPGRADE_REQUIRED`), when there is no account API key with **Workspace admin**, or when the user prefers to click. Walk the user through it and check the result with `SetupStatus.graphql`, which works on every plan.

## Who can

Creating a workspace takes the **Admin**, **Workspace Settings Admin** or **Workspace Admin** role. Developers, Analysts and Business users cannot create one.

## Steps

1. **Create the workspace.** From **Platform settings**, select **New workspace** and give it a name, usually the name of the dbt project it will hold. Choose whether people in the organization can join without an invitation; those who join get the read-only Business role.
2. **Connect a git repository.** Choose the provider (GitHub, GitLab, Azure Repos or Bitbucket), then how Paradime connects:
   - **GitHub App**: pick the installation and the repository.
   - **GitLab connection** (gitlab.com or GitLab Self-Managed): install the connection if needed, then pick the project.
   - **Deploy key (SSH)**, any provider: enter the repository's SSH URI, then add the deploy key Paradime shows to the repository **with write access**. Adding a deploy key needs admin rights on the repository.

   The repository can be empty or an existing dbt project. If the project is in a folder, fill in **dbt project path (optional)**.
3. **Choose environments and add connections.** Pick **Code IDE** (development), **Bolt** (production scheduler) and **Agent** (DinoAI background agent), in any combination, and for each enter the warehouse credentials. The user types these into the app; they do not pass through the agent.
4. **Invite the team.** **Settings → Users**: invite people with the Admin, Developer or Business role (more roles with role-based access control).

The workspace then appears in the workspaces list and the Code IDE can open against the repository. If the IDE cannot clone it, the deploy key from step 2 is missing or lacks write access.
