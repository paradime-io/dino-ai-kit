# Publishing to the plugin directories

The filled-in submission sheets for the first listing are in [listings/](listings/README.md).

One plugin folder, `plugins/dino-ai/`, published under the name `paradime`. Each directory has its own route and its own rules. Requirements below were read from each vendor's documentation in November 2026; check the linked page before a release, because they change.

## Before any release

1. Set the new version everywhere: the four `plugin.json` files under `plugins/dino-ai/`, the two marketplace files that carry a version (`.claude-plugin/`, `.cursor-plugin/`), `package.json`, `KIT_VERSION` in `plugins/dino-ai/scripts/paradime_api.py`, `metadata.version` in every `SKILL.md`, and the badge in `README.md`.
2. `bash tests/run-tests.sh` passes.
3. `claude plugin validate ./plugins/dino-ai --strict --profile directory` passes.

## Claude (Anthropic plugin directory)

- **Where**: the portal at <https://claude.ai/directory/manage>, "Plugin bundle". Pull requests to `anthropics/claude-plugins-official` are not the route.
- **Who**: an account on a paid plan with GitHub connected and push access to this repository.
- **Docs**: <https://claude.com/docs/plugins/submit>, <https://claude.com/docs/plugins/pre-submission-checklist>.
- **What the directory checks, and where this repository meets it**:
  - a README of at least 40 words in the plugin folder: `plugins/dino-ai/README.md`;
  - a `LICENSE` file or a `license` field: both;
  - no `.DS_Store`, symlinks or submodules, no file over 256 KiB that is not an image or font, at most 512 files: `tests/test_repo.py`;
  - hook commands written in full from `${CLAUDE_PLUGIN_ROOT}`: `hooks/prompt-hooks.json`;
  - no credentials in files.
- **Expect a human review**: the hooks run Python scripts, and hooks that run non-shell files are held for a reviewer. The plugin README's "The hooks" section is written for that reviewer.
- **Listing fields** in `.claude-plugin/plugin.json`: `icon`, `documentationUrl`, `supportUrl`, `privacyPolicyUrl`, `termsOfServiceUrl`.
- The plugin declares the Paradime MCP server with its URL taken from the `mcp_url` user option (`${user_config.mcp_url}`), which the directory accepts for a remote server. On claude.ai chat a server whose URL holds a user option is ignored, and Cowork does not prompt for it; Claude Code prompts. The MCP server can also be submitted separately as an MCP connector.

## OpenAI Codex (ChatGPT and Codex plugin directory)

- **Where**: upload a ZIP at <https://platform.openai.com/plugins>.
- **Who**: an organization owner or a member with the Apps Management write permission, in a verified organization.
- **Docs**: <https://developers.openai.com/plugins/deploy/submission>.
- **The directory refuses a package that contains lifecycle hooks.** Build the package without them:

  ```bash
  python scripts/package.py codex      # dist/paradime-codex.zip
  ```

  The script drops `hooks/`, the hook scripts, the `hooks` key in the manifest and the other hosts' manifests. In that package, routing relies on the skill descriptions. Users who install from this repository with `codex plugin marketplace add paradime-io/dino-ai-kit` get the hooks.
- **Manifest**: `.codex-plugin/plugin.json`. The `interface` block has the required fields (`displayName` and `shortDescription` at most 30 characters, `longDescription`, `developerName`, `category`, `capabilities`, `composerIcon`, `logo`) and the four URLs. `tests/test_repo.py` checks the length limits.
- The package has skills only and no MCP server, so the MCP review materials (test cases, demo recording, reviewer credentials, domain verification) do not apply.

## Cursor (Cursor Marketplace)

- **Where**: submit the public repository link at <https://cursor.com/marketplace/publish>. The Cursor team reviews it.
- **Docs**: <https://cursor.com/docs/reference/plugins>.
- **Files**: `.cursor-plugin/marketplace.json` at the repository root, `plugins/dino-ai/.cursor-plugin/plugin.json`.
- **Checklist**: unique lowercase name, clear description, logo committed and referenced by relative path (`assets/logo.svg`), a README that documents usage and configuration, relative paths with no `..`, tested locally.
- Cursor's prompt hook cannot add context, so routing is done by `rules/paradime-data-routing.mdc`, and `hooks/cursor-hooks.json` adds context at session start only.
- Before the listing exists, teams can add this repository as a team marketplace under **Dashboard → Plugins & MCPs**.
- The MCP server URL is declared as the plugin variable `PARADIME_MCP_URL` and used in `mcp/cursor.json`. Cursor's docs show variable substitution in an MCP header; check during review that it is applied to the `url` as well.

## Grok (xAI plugin marketplace)

- **Where**: a pull request to <https://github.com/xai-org/plugin-marketplace> that adds one entry to `.grok-plugin/marketplace.json`, pinned to a commit of this repository.
- **Docs**: that repository's `README.md` and `CONTRIBUTING.md`.
- **Entry** (replace the SHA with the full 40-character commit of the release):

  ```json
  {
    "name": "paradime",
    "description": "DinoAI agents that analyse your data and post the results to Slack, plus guarded SQL, dbt metadata, lineage, Bolt pipelines, dlt ingestion, dashboards and data apps, all through Paradime.",
    "category": "database",
    "source": {
      "source": "url",
      "url": "https://github.com/paradime-io/dino-ai-kit.git",
      "path": "plugins/dino-ai",
      "sha": "0000000000000000000000000000000000000000"
    },
    "homepage": "https://docs.paradime.io/products/dino-ai",
    "keywords": ["paradime", "dinoai"],
    "domains": ["paradime.io"]
  }
  ```

  Then, in that repository, run `python3 scripts/generate-plugin-index.py` and `python3 scripts/validate-catalog.py`.
- **Checklist**: brand-scoped keywords and domains, license stated, source under the official GitHub organization, network endpoints and credentials declared in the README (`plugins/dino-ai/README.md`, "Controls" and "Privacy").
- The Grok manifest declares no hooks: Grok ignores hook output for prompt and session events, so they would do nothing.
- It declares the MCP server (`mcp/grok.json`) with the URL from `${PARADIME_MCP_URL}`, which Grok expands from the environment. The plugin README declares the endpoint, as the checklist asks.
- **After every release**, open a new pull request there that moves the `sha`, or marketplace users stay on the old version.

## npm (optional)

`package.json` and `bin/install.mjs` make the installer runnable with `npx`. The package is not published. Publish `@paradime-io/dino-ai-kit` only if you want to offer `npx` in the README.
