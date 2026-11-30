# Cursor Marketplace

Submit the public repository link at https://cursor.com/marketplace/publish. The Cursor team reviews it. Docs: https://cursor.com/docs/reference/plugins.

## Before submitting

- The repository public.

## What Cursor reads

| File | Content |
| - | - |
| `.cursor-plugin/marketplace.json` | Marketplace `paradime`, one plugin at `plugins/dino-ai` |
| `plugins/dino-ai/.cursor-plugin/plugin.json` | Name `paradime`, description, `logo: assets/logo.svg`, skills, `rules/`, `hooks/cursor-hooks.json`, `mcp/cursor.json`, and the variable `PARADIME_MCP_URL` |
| `plugins/dino-ai/README.md` | Usage and configuration |

## Their checklist, and where the kit meets it

| Checklist item | Status |
| - | - |
| Valid `.cursor-plugin/plugin.json` | Yes |
| Name unique, lowercase, kebab-case | `paradime` |
| Description explains the purpose | Agents first, then the data skills |
| Components have valid files and frontmatter | Skills, rule, hooks file; checked by `tests/test_repo.py` |
| Logo committed and referenced by relative path | `assets/logo.svg` |
| README documents usage and configuration | `plugins/dino-ai/README.md`, including the `PARADIME_MCP_URL` setup |
| Every `${VAR}` in the MCP file declared in the manifest | `PARADIME_MCP_URL`, declared under `variables` |
| Relative paths only, no `..` | Yes |

## Note for the reviewer

Cursor's docs show variable substitution in MCP headers; the plugin uses `${PARADIME_MCP_URL}` in the server `url`. Confirm it is applied there during review.
