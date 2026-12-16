# OpenAI: Codex and ChatGPT plugin directory

Portal: https://platform.openai.com/plugins → **Upload new or existing plugin**. Docs: https://developers.openai.com/plugins/deploy/submission.

## What to submit

A **skills-only** package. The directory takes one remote MCP server per plugin with a stable public HTTPS endpoint, and Paradime's MCP URL differs per company, so the package carries the skills and scripts and no MCP server. Skills-only plugins need no review test cases, demo video or reviewer credentials. The directory also refuses packages with lifecycle hooks; the build script leaves them out.

```bash
python scripts/package.py codex      # writes dist/paradime-codex.zip
```

## Before uploading

- Organization owner, or a member with **Apps Management Write**.
- Business verification done in the organization settings, so the listing shows **Paradime Labs, Inc.** as the developer.

## Listing fields

Imported from `plugins/dino-ai/.codex-plugin/plugin.json` (`interface`); edit there and rebuild the ZIP to change them.

| Field | Value | Limit |
| - | - | - |
| `displayName` | Paradime DinoAI | 15 / 30 |
| `shortDescription` | Data agents for Paradime | 24 / 30 |
| `longDescription` | Agents first, then the data skills, then credentials and controls | 1,016 / 4,000 |
| `developerName` | Paradime Labs, Inc. (the directory uses the verified identity) | |
| `category` | Developer Tools | |
| `capabilities` | Read, Write | |
| `defaultPrompt` | "Build an agent that posts last week's metrics to Slack every Monday", "Build an agent that answers data questions in Slack", "Why did last night's Bolt run fail? Fix it." | 3, each ≤ 128 |
| `websiteURL`, `supportURL`, `privacyPolicyURL`, `termsOfServiceURL` | paradime.io, docs support page, privacy policy, terms of service | |
| `logo`, `composerIcon` | `./assets/logo.svg`, square view box (86 × 86) | square, ≥ 48 px, ≤ 5 MiB |

## After uploading

Open **Metadata & Skills**, wait for the checks, and fix any finding in the package (then upload the corrected ZIP). Skill scans must finish before you can submit. Then **Submit for review** and accept the attestations. Feedback arrives by email.

Users who want the hooks and the bundled MCP server install from the repository instead: `codex plugin marketplace add paradime-io/dino-ai-kit`.
