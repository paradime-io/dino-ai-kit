# DuckDB metadata queries

Check each statement with the `sql-query` skill's guard with `--dialect duckdb`, one at a time.
Replace `analytics` and `orders` with real names.

In Paradime, DuckDB's metadata tool is available in the Code IDE copilot only, not to agents,
and the MCP `run_sql_query` docs do not list DuckDB among its warehouses. Confirm that the
session has a route that reaches the DuckDB or MotherDuck connection before running these;
otherwise give them to the user to run in the Code IDE.

## Schemas

```sql
select s.catalog_name, s.schema_name
from information_schema.schemata s
where s.schema_name not in ('information_schema', 'pg_catalog')
order by s.catalog_name, s.schema_name
```

## Tables and views in a schema

```sql
select t.table_catalog, t.table_schema, t.table_name, t.table_type
from information_schema.tables t
where t.table_schema = 'analytics'
order by t.table_name
```

## Estimated row counts and column counts

```sql
select d.database_name, d.schema_name, d.table_name, d.estimated_size, d.column_count
from duckdb_tables() d
where d.schema_name = 'analytics'
order by d.estimated_size desc
```

`estimated_size` is the estimated number of rows, not bytes.

## Columns of a table

```sql
select c.column_name, c.data_type, c.is_nullable, c.ordinal_position
from information_schema.columns c
where c.table_schema = 'analytics'
  and c.table_name = 'orders'
order by c.ordinal_position
```

Or:

```sql
describe analytics.orders
```
