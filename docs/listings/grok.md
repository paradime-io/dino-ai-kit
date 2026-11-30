# xAI: Grok plugin marketplace

A pull request to https://github.com/xai-org/plugin-marketplace that adds one entry to `.grok-plugin/marketplace.json`. Docs: that repository's `README.md` and `CONTRIBUTING.md`.

## Before opening the PR

- The repository public: xAI's CI clones the pinned commit.
- The commit to pin:

  ```bash
  git ls-remote https://github.com/paradime-io/dino-ai-kit.git refs/heads/main
  ```

## The entry

```json
{
  "name": "paradime",
  "description": "DinoAI agents that analyse your data and post the results to Slack, plus guarded SQL, dbt metadata, lineage, Bolt pipelines, dlt ingestion, dashboards and data apps, all through Paradime.",
  "category": "database",
  "source": {
    "source": "url",
    "url": "https://github.com/paradime-io/dino-ai-kit.git",
    "path": "plugins/dino-ai",
    "sha": "<full 40-character commit from the command above>"
  },
  "homepage": "https://docs.paradime.io/products/dino-ai",
  "keywords": ["paradime", "dinoai", "paradime bolt", "dinoai agent"],
  "domains": ["paradime.io"]
}
```

`keywords` and `domains` are brand-scoped, as xAI asks: they trigger Grok's suggestion of the plugin, so generic words like `dbt` or `sql` would be sent back.

## Steps

1. Fork `xai-org/plugin-marketplace` and branch from `main`.
2. Append the entry to `plugins` in `.grok-plugin/marketplace.json`.
3. Run, and commit the regenerated index:

   ```bash
   python3 scripts/generate-plugin-index.py
   python3 scripts/validate-catalog.py
   python3 scripts/generate-plugin-index.py --check
   ```

4. Open the PR with the body below.

## PR body

```markdown
## What this PR does

- Plugin name: paradime
- Type: remote source
- Source URL + pinned SHA: https://github.com/paradime-io/dino-ai-kit.git, path plugins/dino-ai, sha <sha>
- Homepage: https://docs.paradime.io/products/dino-ai

## Ownership

- [x] I own this plugin or have the right to distribute it.
- [x] The `source` repo is published under our official org (paradime-io).

## Checklist

- [x] Added exactly one entry in `.grok-plugin/marketplace.json` (valid JSON, kebab-case `name`).
- [x] Remote source pins a full 40-char lowercase commit `sha`, and that commit is public + reachable.
- [x] Regenerated `.grok-plugin/plugin-index.json`.
- [x] `python3 scripts/validate-catalog.py` passes locally.
- [x] `python3 scripts/generate-plugin-index.py --check` passes locally.
- [x] `homepage` + clear `description` set.
- [x] License is stated: Apache 2.0 for the plugin, Paradime Skills License for the skills (LICENSE, LICENSE-SKILLS.md).

## Security

- [x] No `curl | bash`, remote-code download/exec, or `postinstall` RCE.
- [x] No reading/exfiltration of secrets, tokens, `.env`, or env vars.
- [x] Hooks and MCP scope are least-privilege: the Grok manifest declares no hooks; one remote MCP server.
- Network endpoints this plugin calls (and why): the user's Paradime MCP server (`https://mcp-<region>.paradime.io/company/<token>/mcp`, from the `PARADIME_MCP_URL` environment variable) for Paradime's tools; and, when a skill runs a request, the user's Paradime GraphQL API endpoint under `paradime.io`. No telemetry.
- Credentials/permissions it requires (and why): the user's Paradime sign-in for the MCP server (OAuth in the browser), or the user's own Paradime API key (`PARADIME_API_SECRET`), read by `scripts/paradime_api.py` and sent only over HTTPS to `*.paradime.io`. No warehouse credentials.

## Notes for reviewers

Paradime Labs publishes this plugin from its official GitHub organization. The plugin README (plugins/dino-ai/README.md) describes everything it runs and sends.
```

## After each release

Open a new PR that moves the `sha`, and regenerate the index. Do not add a second entry.
