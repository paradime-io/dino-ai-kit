# Use the metric definitions that already exist

Sources: the Paradime Discovery API docs and this kit's `discovery-metadata` skill; Snowflake's docs for the `SEMANTIC_VIEW` clause, querying semantic views, and the `INFORMATION_SCHEMA` views `SEMANTIC_VIEWS`, `SEMANTIC_METRICS`, `SEMANTIC_DIMENSIONS` and `SEMANTIC_TABLES`.

A dashboard that counts revenue its own way disagrees with every other report. Before writing a chart's SQL, look for a definition the data team already agreed, in this order, and say in each dataset's `description` which one the chart uses.

| Where the definition lives | When to use it | How the chart's SQL gets it |
| - | - | - |
| A Snowflake semantic view | The warehouse is Snowflake and a semantic view covers the metric | The chart queries the view: the warehouse computes the metric |
| A dbt metric or semantic model | The dbt project defines the metric | You write SQL that follows the definition exactly, against the model it is built on |
| A mart model's documented column | Neither exists | Aggregate the documented column, with the filters its description states |

## Snowflake semantic views

A semantic view stores logical tables, relationships, dimensions, facts and metrics in Snowflake, and computes each metric when it is queried. A `SELECT` reads it, so it works through the Paradime connector's `run_sql_query`. `SHOW SEMANTIC VIEWS` and `DESCRIBE SEMANTIC VIEW` do not: the tool runs every statement inside an outer `SELECT`. Read the `INFORMATION_SCHEMA` views instead, one database at a time.

Find the views and what they offer:

```sql
select catalog, schema, name, comment
from analytics.information_schema.semantic_views
order by catalog, schema, name
```

```sql
select semantic_view_name, table_name, name, data_type, expression, comment
from analytics.information_schema.semantic_metrics
where semantic_view_name = 'REVENUE'
order by table_name, name
```

`semantic_dimensions` has the same shape for dimensions, and `semantic_tables` names the base table behind each logical table. A metric's `expression` is the SQL Snowflake computes; show it to the user when they ask what a number counts. Private metrics are listed only for a role with `REFERENCES` or `OWNERSHIP` on the view, and cannot be queried.

Query a metric by dimensions:

```sql
select *
from semantic_view(
  analytics.semantic.revenue
  dimensions orders.order_month, customers.region
  metrics orders.net_revenue
)
```

- Name each metric and dimension with its logical table (`orders.net_revenue`). Aliases work: `orders.net_revenue as revenue`.
- At least one of `METRICS`, `DIMENSIONS` or `FACTS`. `FACTS` and `METRICS` cannot be combined.
- A dimension must come from a logical table related to the metric's table, at the same or a finer grain. Snowflake's `SHOW SEMANTIC DIMENSIONS IN <view> FOR METRIC <metric>` lists the valid ones, but it is a `SHOW` and cannot go through the tool; pick dimensions from `semantic_dimensions` and let an error from the test run name a dimension that does not fit.
- Filter inside the clause with `WHERE`, written in dimensions: `where customers.region = 'EMEA'`. A `{{name}}` filter from the dashboard goes there, under the same rule as any filter: a fixed list of values or a date.
- The role of the viewer's Paradime connection needs `SELECT` on the semantic view itself; it does not need access to the base tables.

The guard accepts these statements as read-only. Test each one in the session (step 4 of `SKILL.md`) before it goes on the dashboard.

## dbt metrics and semantic models

Paradime's Discovery API returns the project's metric definitions, but no endpoint computes their values. So the definition decides the SQL, and `run_sql_query` runs it.

1. **List the metrics.** On the API route, `DefinedMetrics.graphql` from the `discovery-metadata` skill (`$KIT/skills/discovery-metadata/references/graphql/`) with `{"environmentSlug": "<bolt environment>", "first": 100}` returns each metric's `name`, `label`, `description`, `metricType`, `typeParams`, `filter` and `parents`. With only MCP tools, find the metric YAML in the repository with `ripgrep_search` (for `metrics:` and `semantic_model`) and `read_file`.
2. **Read the full definition in the repository.** `typeParams` names the measure or the input metrics, and `filter` the metric's own filter; the aggregation and expression, the entity keys and the time dimension are in the semantic model YAML. There are two layouts: the older one has a top-level `semantic_models:` key with `measures`; in the newer one the semantic model sits under the model itself, entities and dimensions are set on its columns, and `type: simple` metrics take the place of measures. Read whichever the project uses: do not infer an aggregation from a name.
3. **Write the SQL from it.** Aggregate the measure's expression with its aggregation, apply the metric's filter, group by the time dimension at the chart's grain and by the dimensions the chart shows, and select from the production relation of the parent model (`get_lineage` and `get_column_level_lineage` name it as `relation`, `database.schema.table`). For a ratio metric, return the numerator and the denominator and divide in SQL. For a cumulative or derived metric, follow its definition step by step and say so in the description.
4. **Say which definition it follows.** The dataset `description` names the dbt metric (`metric: net_revenue, from semantic model orders`), so a reader can compare it with the project.

When the project has saved queries (`savedQueries` in the Discovery API's `definition` state), prefer a saved query that already groups the metric by the chart's dimensions.
