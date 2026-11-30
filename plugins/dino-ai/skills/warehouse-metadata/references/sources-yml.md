# Worked example: a dbt `sources.yml` from warehouse metadata

A dbt source declares a raw table that dbt reads but does not build. The file needs the
database, the schema, and each table with its columns. All of that is warehouse metadata.

## 1. Agree the scope

Ask, or confirm from the request:

- which database and schema (BigQuery: project and dataset; ClickHouse: database),
- all tables in it or a named list,
- the source `name` to use in `{{ source('name', 'table') }}` (default: the schema name),
- where the file goes. Follow the project's convention, for example
  `models/staging/<source>/_<source>__sources.yml`. Search the repository for existing
  `sources:` blocks first, and extend the existing file if the source is already declared.

## 2. Read the metadata

Use the route from SKILL.md step 2.

Route B (catalog SQL), one statement for the whole schema instead of one per table. Snowflake:

```sql
select c.table_name, c.column_name, c.data_type, c.ordinal_position, c.comment
from RAW.information_schema.columns c
where c.table_schema = 'PUBLIC'
order by c.table_name, c.ordinal_position
```

Check it with `sql_guard.py check --limit 1000`. If 1,000 rows come back the list is cut off:
split by table (`and c.table_name in (...)`) and run it again per group. The other warehouses'
column queries are in their reference files; drop the `table_name` filter the same way.

Route A (DinoAI agent, consumes credits, needs a yes):

```bash
python3 "$KIT/scripts/dino_agent.py" run --message "Use list_all_tables_in_snowflake_schema for database RAW, schema PUBLIC, then list_all_columns_in_snowflake_table for each table. Reply with only CSV in one fenced block with the header table_name,column_name,data_type,comment. Do not run SQL queries and do not change any file."
```

You can also ask the agent to write the file itself and open a pull request, since DinoAI
generates `sources.yml` from these tools directly. That changes the repository, so it needs
the user's yes to that specific action; the `dinoai-agents` skill covers it.

## 3. Write the file

Start from [../assets/sources.template.yml](../assets/sources.template.yml) and fill it from the metadata:

```yaml
version: 2

sources:
  - name: raw
    description: ""
    database: RAW
    schema: PUBLIC
    tables:
      - name: orders
        description: ""
        columns:
          - name: order_id
            description: ""
            data_type: NUMBER
          - name: ordered_at
            description: ""
            data_type: TIMESTAMP_NTZ
```

Rules:

- `name` under `tables` is the table's name as dbt should write it. On Snowflake use lower case
  for tables stored in upper case (dbt upper-cases unquoted names). For a table created with
  quoted mixed case, add `identifier: "My_Table"` and `quoting: {identifier: true}` to that table.
- Copy descriptions from warehouse comments when they exist. Leave `description: ""` when there
  is none. Do not invent a description from the column name.
- Keep `data_type` exactly as the warehouse reports it.
- Keep the columns in ordinal order.
- Do not add tests or `freshness` blocks unless the user asks: a `loaded_at_field` has to be a
  real load-timestamp column, which metadata alone does not identify.
- Column names and types are not personal data, so the file is safe to commit. Sample values are not, so add none.

## 4. Check it

- The YAML parses.
- Every table and column in the file exists in the metadata you read, and the counts match.
- If the project is available locally with dbt installed, `dbt parse` confirms dbt accepts the
  file. In Paradime, the next Bolt run or a DinoAI agent can run it.

Show the user the file and the table and column counts. Writing the file to the working tree is
the edit they asked for; committing, pushing or opening a pull request is a separate step that
needs its own request.
