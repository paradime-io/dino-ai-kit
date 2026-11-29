# Snowflake metadata queries

Run each statement through the `sql-query` skill's guard with `--dialect snowflake`, one at a
time. Replace `ANALYTICS`, `PROD` and `ORDERS` with real names. Unquoted names are upper case in
Snowflake, and the values compared in `WHERE` clauses are upper case strings.

Each database has its own `INFORMATION_SCHEMA`, so qualify it with the database.

## Databases

```sql
show databases
```

## Schemas in a database

```sql
select s.schema_name, s.schema_owner, s.created, s.last_altered
from ANALYTICS.information_schema.schemata s
order by s.schema_name
```

## Tables and views in a schema, with row counts and sizes

```sql
select t.table_schema, t.table_name, t.table_type, t.row_count, t.bytes,
       t.created, t.last_altered, t.comment
from ANALYTICS.information_schema.tables t
where t.table_schema = 'PROD'
order by t.bytes desc nulls last
```

`row_count` and `bytes` are maintained by Snowflake for tables and are `null` for views.

## Columns of a table

```sql
select c.column_name, c.data_type, c.is_nullable, c.character_maximum_length,
       c.numeric_precision, c.numeric_scale, c.ordinal_position, c.comment
from ANALYTICS.information_schema.columns c
where c.table_schema = 'PROD'
  and c.table_name = 'ORDERS'
order by c.ordinal_position
```

Or, shorter, with the same information the DinoAI tool uses:

```sql
describe table ANALYTICS.PROD.ORDERS
```

## Find a table or column by name

```sql
select c.table_schema, c.table_name, c.column_name, c.data_type
from ANALYTICS.information_schema.columns c
where c.column_name ilike '%CUSTOMER_ID%'
order by c.table_schema, c.table_name
```

## Two relations that differ only by case

The cause of the catalog error "dbt found two relations in your warehouse with similar
database identifiers":

```sql
select t.table_schema, t.table_name, t.created, t.last_altered, t.row_count
from ANALYTICS.information_schema.tables t
where t.table_schema = 'SRC'
  and upper(t.table_name) = 'MY_TABLE'
```

## Notes

- `comment` is written `t.comment` and `c.comment` on purpose: an unqualified `comment` makes
  the guard classify the statement as a write.
- `INFORMATION_SCHEMA` shows only objects the connection's role has privileges on.
- Query history lives in `SNOWFLAKE.ACCOUNT_USAGE`, which needs its own grant. See `query-performance.md`.
