# BigQuery metadata queries

Run each statement through the `sql-query` skill's guard with `--dialect bigquery`, one at a
time. Replace `my-project`, `analytics`, `orders` and the region `region-us` with real values.

BigQuery calls a schema a dataset. `INFORMATION_SCHEMA` views are qualified by a dataset
(`project.dataset.INFORMATION_SCHEMA.X`) or by a region (`` `region-us`.INFORMATION_SCHEMA.X ``),
depending on the view. Queries on `INFORMATION_SCHEMA` are billed like other queries.

## Datasets in a project

```sql
select s.schema_name, s.location, s.creation_time, s.last_modified_time
from `my-project`.INFORMATION_SCHEMA.SCHEMATA s
order by s.schema_name
```

This lists datasets in the default `US` multi-region. For another location, use the region
qualifier: `` `my-project`.`region-eu`.INFORMATION_SCHEMA.SCHEMATA ``.

## Tables and views in a dataset

```sql
select t.table_name, t.table_type, t.creation_time
from `my-project.analytics`.INFORMATION_SCHEMA.TABLES t
order by t.table_name
```

## Row counts and sizes

```sql
select ts.table_schema, ts.table_name, ts.total_rows, ts.total_logical_bytes, ts.total_physical_bytes
from `my-project`.`region-us`.INFORMATION_SCHEMA.TABLE_STORAGE ts
where ts.table_schema = 'analytics'
order by ts.total_logical_bytes desc
```

`TABLE_STORAGE` is a regional view and needs permission to read table storage metadata. If the
role lacks it, report that instead of running `COUNT(*)` on every table.

## Columns of a table

```sql
select c.column_name, c.data_type, c.is_nullable, c.ordinal_position,
       c.is_partitioning_column, c.clustering_ordinal_position
from `my-project.analytics`.INFORMATION_SCHEMA.COLUMNS c
where c.table_name = 'orders'
order by c.ordinal_position
```

`is_partitioning_column = 'YES'` marks the column to filter on in every query against the table.

## Column descriptions and nested fields

```sql
select f.column_name, f.field_path, f.data_type, f.description
from `my-project.analytics`.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS f
where f.table_name = 'orders'
order by f.column_name, f.field_path
```

`field_path` expands `STRUCT` and `ARRAY<STRUCT>` columns into their nested fields.

## Notes

- Dataset and table names are case-sensitive.
- Job history (`INFORMATION_SCHEMA.JOBS_BY_PROJECT`) is in `query-performance.md`.
