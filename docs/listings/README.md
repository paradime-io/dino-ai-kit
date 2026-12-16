# Directory submissions

One sheet per listing, with every field filled in and checked against each directory's limits. [../publishing.md](../publishing.md) covers releases after the first listing.

| Listing | Where | Sheet | Visual assets the directory asks for |
| - | - | - | - |
| Claude plugin | claude.ai/directory/manage, **Plugin bundle** | [claude-plugin.md](claude-plugin.md) | The icon in `plugin.json` (`assets/logo.svg`); the README is shown as the listing text |
| Claude connector | claude.ai/directory/manage, **MCP connector** | [claude-connector.md](claude-connector.md) | An icon: [assets/paradime-icon-512.png](assets/paradime-icon-512.png). Screenshots are only for MCP Apps |
| OpenAI (Codex, ChatGPT) | platform.openai.com/plugins | [openai-codex.md](openai-codex.md) | `logo` and `composerIcon` (`assets/logo.svg`). A demo video is only for plugins with an MCP server; this one is skills-only |
| Cursor | cursor.com/marketplace/publish | [cursor.md](cursor.md) | A logo committed to the repository (`assets/logo.svg`) |
| xAI Grok | PR to xai-org/plugin-marketplace | [grok.md](grok.md) | None |

None of the four directories asks for screenshots or a video for these submissions.

## Order

1. Deploy the tool annotations in `paradime-backend` (branch `eng-6427-mcp-tool-annotations`, PR #5731, see [claude-connector.md](claude-connector.md)), then submit the **Claude connector**.
2. Submit the **Claude plugin** (the repository may stay private until it goes live).
3. Upload the **OpenAI** ZIP.
4. Make the repository public, then submit to **Cursor** and open the **xAI** PR with the commit from `main`.
