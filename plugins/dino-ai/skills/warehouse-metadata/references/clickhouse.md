# ClickHouse metadata queries

Run each statement through the `sql-query` skill's guard with `--dialect clickhouse`, one at a
time. Replace `analytics` and `events` with real names. ClickHouse has databases and tables,
with no schema level between them, and names are case-sensitive.

## Databases

```sql
show databases
```

## Tables in a database, with engine, row counts and sizes

```sql
select t.database, t.name, t.engine, t.total_rows, t.total_bytes,
       t.partition_key, t.sorting_key, t.comment
from system.tables t
where t.database = 'analytics'
order by t.total_bytes desc
```

`total_rows` and `total_bytes` are `null` for engines that cannot report them cheaply, such as
views. `sorting_key` lists the columns to filter on for a fast query.

## Columns of a table

```sql
select c.name, c.type, c.position, c.default_kind, c.comment
from system.columns c
where c.database = 'analytics'
  and c.table = 'events'
order by c.position
```

Or:

```sql
describe table analytics.events
```

## Notes

- `comment` and `table` are written with their alias (`t.comment`, `c.table`) so the guard does
  not read them as statement keywords.
- The `system` database is visible according to the connection user's grants.
