# Trino metadata queries

Run each statement through the `sql-query` skill's guard with `--dialect trino`, one at a time.
Replace `hive`, `analytics` and `orders` with real names. Every object is
`catalog.schema.table`, and each catalog has its own `information_schema`.

## Catalogs

```sql
show catalogs
```

## Schemas in a catalog

```sql
show schemas from hive
```

## Tables and views in a schema

```sql
select t.table_schema, t.table_name, t.table_type
from hive.information_schema.tables t
where t.table_schema = 'analytics'
order by t.table_name
```

## Table comments

```sql
select tc.schema_name, tc.table_name, tc.comment
from system.metadata.table_comments tc
where tc.catalog_name = 'hive'
  and tc.schema_name = 'analytics'
order by tc.table_name
```

## Columns of a table

```sql
select c.column_name, c.data_type, c.is_nullable, c.ordinal_position
from hive.information_schema.columns c
where c.table_schema = 'analytics'
  and c.table_name = 'orders'
order by c.ordinal_position
```

Or, with comments:

```sql
describe hive.analytics.orders
```

## Row count and column statistics

```sql
show stats for hive.analytics.orders
```

The last row holds the table's estimated `row_count`. The figures are the connector's
statistics: they can be missing or stale, depending on the underlying system.

## Notes

- Always filter `information_schema` by `table_schema`. Without it Trino asks the underlying
  system for every schema, which is slow.
- What metadata exists depends on the connector behind each catalog.
