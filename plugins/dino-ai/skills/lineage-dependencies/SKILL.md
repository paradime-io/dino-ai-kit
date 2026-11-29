---
name: lineage-dependencies
description: Answers upstream and downstream dependency questions for a dbt project in Paradime, at model level (Discovery API parents, children, ancestors, full lineage feed, exposures) and at column level (Paradime column-level lineage, which continues into BI dashboards and ingestion tools), and reads the Lineage Diff report of a pull request. Use when the user asks "what depends on this model", "what feeds this table", "where does this column come from", "what breaks if I change, rename or drop this model or column", "which dashboards use this", "show the lineage", "impact analysis", "blast radius", or "what does this pull request affect downstream". Produces a compact text lineage tree and a Mermaid diagram for small graphs. Not for model descriptions, test results, ownership or freshness (use discovery-metadata), not for querying data (use sql-query), and not for warehouse tables dbt does not manage (use warehouse-metadata).
license: Paradime DinoAI Skills License. See LICENSE-SKILLS.md
metadata:
  author: Paradime
  version: "0.1.0"
---

# Lineage and dependencies

Lineage is the graph of which data assets are built from which. Paradime has it at two grains,
and the question decides which one to use:

| Grain | Answers | Source |
| - | - | - |
| Model | Which models, sources, seeds, snapshots, tests and exposures depend on this node | dbt artifacts of Bolt runs: MCP `get_lineage`, or the Discovery API |
| Column | Where one column's value comes from and which columns, BI fields and syncs read it | Paradime's catalog lineage graph: MCP `get_column_level_lineage`, or a DinoAI agent |

Model lineage says that `fct_revenue` depends on `fct_orders`. Only column lineage, or reading
the downstream SQL, says whether it uses the column about to change. Use both for an impact analysis.

## Connect to Paradime

Use the first backend this session has. Never ask for warehouse credentials: Paradime holds the connection.

1. **Paradime MCP tools** (`get_lineage`, `get_column_level_lineage`, `get_exposures`,
   `get_node_details`, `get_model_health`, `search_catalog`, under any server name): call them
   directly. `get_column_level_lineage` needs the user to have the production lineage access right.
2. **Paradime API**: run the kit scripts. `KIT` is the kit root the session hook prints as
   `DinoAI Kit root`; without it, use `${CLAUDE_PLUGIN_ROOT}` or the folder two levels above
   this file. `python3 "$KIT/scripts/paradime_api.py" check` must print `"ok": true` and list
   `discovery:read` (the "Discovery API Viewer" capability) for model lineage. Column lineage
   over the API goes through a DinoAI agent and needs the "DinoAI agent API" capability.
3. Neither works: stop and use the `paradime-setup` skill.

Model lineage needs at least one completed Bolt run in the environment. Column lineage needs a
built catalog; a column added since the last catalog build is not in the graph yet.

## Step 1: Resolve the node

Get the exact node before tracing, because a wrong name returns an empty graph that looks like
"no dependencies".

- With MCP: `search_catalog` with the name or business term (`query`, `limit` default 5, at
  most 25). For a dbt asset the result's `key` is its `unique_id`.
- With the API: the unique id is `<resource_type>.<project>.<name>`, for example
  `model.demo_sales_project.order_items` or `source.demo_sales_project.raw.orders`. The project
  name is `dbtProjectName` from the `discovery-metadata` skill's `EnvironmentOverview` query,
  which also explains how to find the environment slug.

## Step 2: Model-level lineage

### With MCP

`get_lineage` returns the graph around a node and can be filtered by type, depth and direction
(read the tool's input schema for the argument names). Each node names its production table as
`relation` (`database.schema.table`); tests, exposures and ephemeral models have none.
`get_exposures` lists downstream dashboards, apps and analyses.

### With the Discovery API

| Question | Query file in `references/graphql/` | Variables |
| - | - | - |
| Everything upstream of one model | `ModelAncestors` | `environmentSlug`, `uniqueId` |
| Upstream of every model | `ModelLineage` | `environmentSlug`, `first` |
| What directly depends on a source | `SourceDependents` | `environmentSlug`, `uniqueIds` |
| Which dashboards and tools read which models, and their health | `ExposureHealth` | `environmentSlug`, `first` |
| The whole graph, for any downstream or multi-hop question | `FullLineage` | `environmentSlug` |

`children` returns one generation only, and there is no "descendants" field. For a downstream
question, fetch the whole graph once and walk it locally:

```bash
python3 "$KIT/scripts/paradime_api.py" graphql \
  --query-file "$KIT/skills/lineage-dependencies/references/graphql/FullLineage.graphql" \
  --variables '{"environmentSlug": "production"}' > "$TMPDIR/lineage.json"

python3 "$KIT/skills/lineage-dependencies/assets/lineage_walk.py" \
  --file "$TMPDIR/lineage.json" --node fct_orders --direction down
```

`lineage_walk.py` reads that file and nothing else. Its options:

| Option | Meaning |
| - | - |
| `--node` | unique id, or a name that matches exactly one node (it lists candidates otherwise, exit code 1) |
| `--direction up`, `down`, `both` | default `down` |
| `--depth N` | generations to walk; default all |
| `--types model,exposure` | show only these resource types |
| `--format tree`, `mermaid`, `json` | default `tree` |

Write the feed to a temporary file, not into the repository. A parent id shown as
`[not in this feed]` belongs to another project (dbt Mesh): say so instead of dropping it.

## Step 3: Column-level lineage

### With MCP

Call `get_column_level_lineage` with the model (name or `unique_id`) and the column.

| Argument | Default | Limit |
| - | - | - |
| `upstream_depth` | 2 | at most 10 hops |
| `downstream_depth` | 2 | at most 10 hops |

- Start at the default depth of 2. Raise it only when the trace stops short, because one answer
  is capped at 150 nodes and 400 edges and the tool says so when it truncates.
- Each edge names the source, the target, the kind of transformation and the expression, for
  example `SUM(amount)`. Endpoints are written `<unique_id>.<column>`. An endpoint with no
  column means the value decided which rows came back (a filter or join), not a field's value.
- Downstream traces continue into connected integrations: Looker explores and dashboards,
  Tableau worksheets, Power BI datasets, Hightouch syncs. Upstream traces reach the Fivetran
  source columns. Only integrations the workspace has connected appear.
- The trace must start from a dbt model, source, seed or snapshot column. It cannot start from
  a dashboard or BI field. To go from a dashboard backwards, find its models with
  `search_catalog` or `get_exposures`, then trace those columns downstream.

Read the tool's reply before concluding, because an empty trace has five different meanings:

| The tool says | Do this |
| - | - |
| The model name is ambiguous, with candidates | Retry with the right `unique_id` |
| It traced a node with a different project prefix (in warnings) | Tell the user which node was traced |
| It suggests a close name | Confirm with the user, then retry |
| The column is unknown on that asset | Check the column name with `get_node_details`. Do not fall back to a table-level answer |
| No lineage has been built | Say the lineage does not exist yet. That is not "no dependencies". A catalog refresh builds it (`discovery-metadata` skill, needs consent) |

Nodes whose SQL was only partly parsed carry that status. Report it, because the graph has a gap there.

### Without MCP: ask a DinoAI agent

There is no public GraphQL field for column lineage. A DinoAI agent (an AI agent that runs
inside the Paradime workspace) has the `get_column_level_lineage` tool. Starting an agent
session consumes DinoAI credits, so tell the user and get a yes first.

```bash
python3 "$KIT/scripts/dino_agent.py" run --message "Use get_column_level_lineage for column amount of model model.demo_sales_project.fct_orders with downstream_depth 3 and upstream_depth 0. List every edge as source -> target with the transformation and expression, then list each BI asset reached with its type and name. Do not change any file."
```

The answer is the agent's summary of the trace, so quote it as such. Exit code 5 means the run
failed, 6 that it was still running at the timeout (check it with
`dino_agent.py status --session <id>`).

## Step 4: Impact analysis before a change

Use this before changing, renaming or dropping a model or column.

1. **State the change precisely**: which node, which column, and whether it is a rename, a
   removal, a type change or a logic change. The kind decides what breaks: a removal breaks
   every reader; a logic change breaks nothing structurally but changes every downstream number.
2. **Column grain first**, when a column is named: trace it downstream (step 3). This gives the
   columns and BI fields that actually read it.
3. **Model grain**: walk downstream from the model (step 2) to get every dependent model, test,
   snapshot and exposure. For a dropped model this is the full list. For a column change it is
   the candidate list that step 2 narrows.
4. **Exposures and BI**: list the exposures reached (`ExposureHealth` gives `ownerName`,
   `ownerEmail`, `url`) and the BI assets from the column trace. Put these first in the answer:
   a broken dashboard is noticed before a broken model.
5. **Check what the graph cannot show**: for direct children, read the SQL (`read_file` MCP
   tool, or the repository) for uses the column trace could miss, such as `select *`, macros
   that build column lists, and partly parsed nodes. Also check tests on the column, contracts
   on public models (`ContractedModels` in the `discovery-metadata` skill), and models with
   `access: public`, which other projects may consume.
6. **Report** in this order: what was analysed and as of when; BI assets and exposures at risk
   with owners; downstream models by distance (direct first); tests that will fail or need
   editing; what could not be verified. Give counts, then names.

When the change is already on a branch with an open pull request, the Lineage Diff report
gives the same blast radius computed by Paradime. Read
[references/lineage-diff.md](references/lineage-diff.md) when the user asks about a pull
request's downstream impact, the `Paradime Lineage Diff` check, or generating that report from
a Bolt run.

## Step 5: Present the graph

Use a nested list for anything over a handful of nodes. Direction is stated once in the
heading, each level is one hop, and the resource type is in brackets:

```text
Downstream of stg_orders [model]: 1 exposure, 2 model, 1 test
stg_orders [model]
  - fct_orders [model]
    - revenue_dash [exposure]
    - not_null_fct_orders_id [test]
  - int_orders [model]
    - fct_orders [model] (shown above)
```

Rules that keep it readable:

- Start with the counts by type, so the size of the impact is clear before the detail.
- Show a node's subtree once and mark later occurrences `(shown above)`.
- Past about 40 lines, show the first two levels plus all exposures, and give the rest as counts.
- For a column trace, write one line per edge: `stg_orders.amount -> fct_orders.revenue  (SUM(amount))`.

Add a Mermaid diagram only when the graph has 30 nodes or fewer; larger diagrams are
unreadable. `lineage_walk.py --format mermaid` prints one (`flowchart LR`, arrows pointing from
parent to child, the start node outlined) and warns on standard error above 30 nodes. Narrow a
large graph with `--depth` or `--types model,exposure` before drawing it.

## Failures

| Symptom | Cause and next step |
| - | - |
| `Either the API key was not provided, or it is invalid` on `environment` | The key lacks `discovery:read`. Use the MCP tools, or a key with Discovery API Viewer |
| Empty `lineage`, or an MCP error about no discovery data | No completed Bolt run with dbt artifacts in that environment |
| The model is missing from the graph | It was added after the last Bolt run, or the slug points at another environment |
| Column trace says no lineage exists | The catalog has not been built or its build is failing. See the catalog errors in the `discovery-metadata` skill's `references/catalog-refresh.md` |
| Column trace was truncated | Lower the depth, or trace upstream and downstream in separate calls |
| A dashboard the user expects is absent | The BI tool is not connected as a Paradime integration, or the dashboard is not declared as a dbt exposure. State which of the two sources you checked |
