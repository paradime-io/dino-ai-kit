# Amazon Redshift metadata queries

Run each statement through the `sql-query` skill's guard with `--dialect redshift`, one at a
time. Replace `analytics`, `public` and `orders` with real names. Unquoted names are lower case.

`information_schema` describes the database the connection is in. To look at another database,
the connection has to point at it, or use the `svv_` views that span databases where your
cluster has them.

## Databases

```sql
select d.datname as database_name
from pg_database d
where d.datistemplate = false
order by d.datname
```

## Schemas

```sql
select n.nspname as schema_name
from pg_namespace n
where n.nspname not like 'pg_%'
  and n.nspname <> 'information_schema'
order by n.nspname
```

## Tables and views in a schema

```sql
select t.table_schema, t.table_name, t.table_type
from information_schema.tables t
where t.table_schema = 'public'
order by t.table_name
```

## Row counts, sizes and table design

```sql
select i."schema", i."table", i.tbl_rows, i.size as size_mb, i.diststyle, i.sortkey1,
       i.unsorted, i.stats_off
from svv_table_info i
where i."schema" = 'public'
order by i.size desc
```

`size` is in megabytes. By default `svv_table_info` is visible to superusers only, so an empty
result can mean the connection's user has no access to the view. It also leaves out empty
tables. A high `stats_off` means the row count is stale.

## Columns of a table

```sql
select c.column_name, c.data_type, c.character_maximum_length, c.numeric_precision,
       c.is_nullable, c.ordinal_position
from information_schema.columns c
where c.table_schema = 'public'
  and c.table_name = 'orders'
order by c.ordinal_position
```

## Notes

- Late-binding views do not appear in `information_schema.columns`.
- Column and table descriptions are stored in `pg_catalog` (`pg_description`); the DinoAI
  Redshift tools return them, which is simpler than joining for them here.
