# Claude: Paradime plugin

Portal: https://claude.ai/directory/manage → **Submit new** → **Plugin bundle**. Docs: https://claude.com/docs/plugins/submit and the pre-submission checklist.

## Before submitting

- Your GitHub account connected on claude.ai (in the Paradime organization), with push access to `paradime-io/dino-ai-kit`, and the Claude GitHub App installed on the repository. The repository can stay private while you validate and submit; it must be public before the listing goes live.
- `claude plugin validate ./plugins/dino-ai --strict --profile directory` passes.

## 1. Source

| Field | Value |
| - | - |
| Repository | `paradime-io/dino-ai-kit` |
| Plugin path | `plugins/dino-ai` |
| Branch or tag | `main` |

Select **Validate**. A result applies to one commit: validate again after every push.

## 2. Listing details

Read from the repository, nothing to type: name `paradime`, display name **Paradime DinoAI**, description from `plugins/dino-ai/.claude-plugin/plugin.json`, the README in `plugins/dino-ai/` as the listing text, icon `assets/logo.svg`, and the documentation, support, privacy and terms URLs from `plugin.json`. To change any of them, edit the file, push, and validate again.

## 3. Data handling

| Question | Answer |
| - | - |
| Reads or stores personal data | It reads what the user asks it to query in their warehouse through Paradime, which can include personal data under the user's Paradime permissions. It stores nothing outside the user's own project: query results the user asks to keep are saved as files in their working directory. |
| Sends data to services other than its declared connectors | Yes, to one: the Paradime GraphQL API at the user's own endpoint under `paradime.io`, when a skill runs a request with the user's Paradime API key. The scripts refuse any other host unless the user sets `PARADIME_ALLOW_CUSTOM_ENDPOINT=1` for a private deployment. No telemetry. |
| How long it keeps data | It keeps nothing itself. Files it writes stay in the user's project until the user deletes them. |
| Intended for people under 18 | No. |

## 4. Compliance

Contact email: the submitter's paradime.io address. Select all four acknowledgements.

## 5. Review and submit

- **How new versions reach the directory:** GitHub push webhook (needs admin on the repository).
- **Auto-publish passing versions:** on, after the first version is approved.

## What review will look at

Expect the plugin to be held for a reviewer, for two documented reasons. The plugin README's "The hooks", "Controls" and "Privacy" sections are written for that reviewer.

| Finding | Why | What to tell the reviewer |
| - | - | - |
| Scripts the validator couldn't follow | The `SessionStart` and `UserPromptSubmit` hooks run `scripts/run_python.sh`, which runs a Python file | The hooks only pattern-match the prompt and read whether credentials exist; no network, no writes, `{}` on any error, off with `DINO_AI_ROUTING=off`. Source in `scripts/router/` |
| Uses a credential from the user's machine | `scripts/paradime_api.py` reads `PARADIME_API_SECRET` (or `~/.paradime/credentials`, the file `paradime login` writes) and sends it to the user's Paradime API endpoint | It is the user's own Paradime API key, sent only over HTTPS to hosts under `paradime.io`, never printed, and only when a skill runs a Paradime request the user asked for |

The bundled MCP server takes its URL from the `mcp_url` user option (`${user_config.mcp_url}`), which the directory accepts. On claude.ai chat and Cowork that option is not filled in, so users there get Paradime's tools from the connector listing ([claude-connector.md](claude-connector.md)); submit both and pair them.

## After publishing

Merges to `main` become new versions; raise `version` in all four `plugin.json` files with each release (see [../publishing.md](../publishing.md)).
