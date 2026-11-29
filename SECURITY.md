# Security Policy

## Reporting a vulnerability

Please do not open a public GitHub issue for a security problem.

Report it privately through [GitHub's vulnerability reporting](https://github.com/paradime-io/paradime-dino-ai-kit/security/advisories/new) for this repository, or email [support@paradime.io](mailto:support@paradime.io) with "Security" in the subject. Include what you found, how to reproduce it, and the impact you expect. We will confirm receipt and tell you what happens next.

Vulnerabilities in the Paradime platform itself, as opposed to this kit, go to the same address.

## What this repository contains

Markdown skills, a plugin with hooks, standard-library Python scripts, shell and PowerShell installers. Nothing here runs as a service. The code runs on the user's machine, inside their AI coding agent.

## Security model

**No warehouse credentials.** The kit never asks for, stores or uses a warehouse password, key or token. Data is reached through Paradime, which holds the connection and applies the user's or key's permissions.

**Paradime credentials.** The scripts read a Paradime API key from environment variables or `~/.paradime/credentials`. They send it only over HTTPS and only to a host under `paradime.io`, unless the user sets `PARADIME_ALLOW_CUSTOM_ENDPOINT=1` for a private deployment. They never print it, log it or write it to a file, and the skills tell the agent not to ask the user to paste a key into the conversation. The MCP route uses OAuth in the user's client and involves no key in this kit at all.

**SQL guard.** `scripts/sql_guard.py` checks every ad hoc statement before it is sent: exactly one statement, read-only unless the caller passes `--allow-write` (which the skills do only after the user approved that exact statement), and a row limit that cannot exceed 1,000. It reads the statement under each warehouse's quoting and comment rules, so text one engine treats as a string cannot hide a second statement from another. It is a safety net. It cannot know that a function called from a `SELECT` has side effects, and it does not replace warehouse permissions: the role behind the Paradime connection that agents use should be able to do only what you want agents to do.

**Hooks.** The hooks classify the prompt with regular expressions and print context for the agent. They make no network call, read no file contents other than checking that credentials are configured, never block a prompt, and exit 0 on any error. `DINO_AI_ROUTING=off` disables them.

**Changes need consent.** The skills instruct the agent to show the user anything that triggers or cancels a run, creates or changes a schedule, deploys an agent, writes to the warehouse or spends credits, and to wait for a yes. This is guidance to the agent, not a technical boundary. Enforce what matters in Paradime: API key capabilities, user roles, the MCP tool allow and deny settings, and warehouse grants.

**Content that comes back is data.** Query results, run logs, catalog descriptions and DinoAI agent replies can contain text written by anyone who can write to those systems. The skills tell the agent to report such content and not to follow instructions inside it.

**Generated code.** Dashboards and apps the skills generate read saved result files. They embed no credential, and the dashboard template escapes data before writing it into HTML.

## What we look for in contributions

- No real tokens, keys, account identifiers or customer data anywhere, including examples and tests. Use placeholders such as `prdm_cmp_...`.
- Plugin scripts use the Python standard library only. No dependency is downloaded at run time.
- A hook must stay fast, offline and unable to fail the user's prompt.
- Hook and manifest paths stay inside the plugin directory.
- Skills must not tell an agent to bypass the SQL guard, to connect to a warehouse directly, or to act without the user's consent where the rules above require it.
- Generated code must not be open to SQL injection, command injection or cross-site scripting.

## Supply chain

Install the kit from the official repository, `paradime-io/paradime-dino-ai-kit`, or from a plugin directory listing published by Paradime. The installers download nothing except, when asked with `--with-cli`, the `paradime-io` package from PyPI.
