# Refreshing the Paradime catalog

The catalog is the store of warehouse metadata (row counts, sizes, column types) and lineage
that the Discovery API `catalog` fields, `search_catalog` and column-level lineage read. It is
built by `dbt docs generate` on the production environment and rebuilds overnight.

Refresh on demand only when the user needs it now: a column or model added since the last
build is missing, or `catalog` fields are empty.

## Consent

A refresh runs `dbt docs generate` against the warehouse and, when DataHub or Altimate is
connected, pushes artifacts to them. Before starting one, tell the user exactly which command or
mutation you will run and that it uses warehouse compute, and wait for a yes. If a refresh is
already running in the workspace, a new request joins it and does not start a second one.

The API key needs the "Catalog admin" capability. To see a failed step's output it also needs
"Bolt schedules metadata viewer" or "Bolt schedules admin".

## Option 1: GraphQL mutation (kit script, no install)

```bash
python3 "$KIT/scripts/paradime_api.py" graphql \
  --query-file "$KIT/skills/discovery-metadata/references/graphql/RefreshCatalog.graphql"
```

It returns `refreshCatalog { ok }`. This document requests the refresh and does not report its
progress; use option 2 or 3 to wait for the result.

## Option 2: Paradime CLI

Needs `pip install paradime-io` (Python 3.11+).

```bash
paradime catalog refresh
```

| Flag | Effect |
| - | - |
| `--no-wait` | Request the refresh and exit without waiting |
| `--timeout` | How long to wait, for example `90s`, `45m`, `2h`, `1h30m`. Default `2h`. On expiry the command fails and the refresh continues |
| `--allow-integration-failures` | Do not fail the command when only an integration step (DataHub or Altimate push) fails |

The command waits for the refresh from SDK version 6.12.0. Earlier versions only request it.
It logs each step: `dbt docs generate`, `Read dbt artifacts`, `Catalog build`, then one push
step per connected integration. On a failed step it prints the error and the last 40 lines of
the step's output.

Exit code 1 means one of: a step failed, the refresh was skipped, it stopped reporting
progress, the timeout expired, its state could not be read for 10 minutes in a row, or Paradime
could not start it.

## Option 3: Python SDK

```python
import time
from paradime import Paradime

# Reads the endpoint, secret and workspace from the environment. Never hard-code them.
import os
paradime = Paradime(
    api_endpoint=os.environ["PARADIME_API_ENDPOINT"],
    api_secret=os.environ["PARADIME_API_SECRET"],
    workspace_uid=os.environ["PARADIME_WORKSPACE_UID"],
)

request = paradime.catalog.refresh()          # token, joined
while True:
    state = paradime.catalog.get_refresh(token=request.token)
    if state is None or state.finished:
        break
    time.sleep(10)
if state is not None:
    print(state.status.value)
    for step in state.steps:
        print(step.label or step.kind, step.status.value)
```

`refresh()` returns a `CatalogRefreshRequest` with `token` and `joined` (`True` when it joined a
refresh that was already running). `get_refresh(token)` returns a `CatalogRefresh` with `status`
(`RUNNING`, `SUCCEEDED`, `FAILED`, `LOST`, `SKIPPED`), `started_at`, `finished_at`, `error`,
`finished` and `steps`. Each step has `kind`, `label`, `status`, `blocking` (`False` for steps
whose failure does not fail the refresh), `progress` and `error`.

## When the refresh fails

The usual causes, with the fix for each, are on
https://docs.paradime.io/get-help/error-list/catalog-and-lineage-errors :

| Error text | Cause | Fix |
| - | - | - |
| `dbt found two relations in your warehouse with similar database identifiers` | Two tables in the warehouse differ only by letter case | Drop or rename one of them in the warehouse. The project is not the problem and `quoting` does not fix it |
| `000606 (57P03): No active warehouse selected in the current session` | The Snowflake connection's warehouse is missing, misspelled, or not granted to the role | Set a valid warehouse on the connection in Settings, Environments |
| `Required var '...' not found in config` | A model calls `var()` with no default, and the build passes no `--vars` | Give the variable a default in `dbt_project.yml` |

While a build is failing the workspace has neither catalog nor lineage until one succeeds.
