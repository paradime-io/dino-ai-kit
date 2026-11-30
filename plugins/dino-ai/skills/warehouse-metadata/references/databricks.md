# Databricks metadata queries

Run each statement through the `sql-query` skill's guard with `--dialect databricks`, one at a
time. Replace `main`, `analytics` and `orders` with real names. With Unity Catalog, objects are
`catalog.schema.table` and each catalog has an `information_schema`.

## Catalogs

```sql
show catalogs
```

## Schemas in a catalog

```sql
show schemas in main
```

## Tables and views in a schema

```sql
show tables in main.analytics
```

With type, format, comment and timestamps:

```sql
select t.table_schema, t.table_name, t.table_type, t.data_source_format,
       t.created, t.last_altered, t.comment
from main.information_schema.tables t
where t.table_schema = 'analytics'
order by t.table_name
```

## Columns of a table

```sql
describe table main.analytics.orders
```

```sql
select c.column_name, c.full_data_type, c.is_nullable, c.ordinal_position, c.comment
from main.information_schema.columns c
where c.table_schema = 'analytics'
  and c.table_name = 'orders'
order by c.ordinal_position
```

## Size, file count and partitioning of a Delta table

```sql
describe detail main.analytics.orders
```

Returns one row with `format`, `numFiles`, `sizeInBytes`, `partitionColumns`, `lastModified` and
more. It works on Delta tables.

## Notes

- `information_schema.tables` has no row count. Use `describe detail` for size; run
  `select count(*)` (filtered on large tables) only when an exact row count is needed.
- `information_schema` exists for Unity Catalog catalogs. On a workspace that still uses
  `hive_metastore`, use the `show` and `describe` statements.
- `comment` is written `t.comment` and `c.comment` so the guard does not read it as a write.
