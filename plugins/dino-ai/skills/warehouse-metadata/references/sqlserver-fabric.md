# SQL Server and Microsoft Fabric metadata queries

Run each statement through the `sql-query` skill's guard with `--dialect sqlserver` or
`--dialect fabric`, one at a time. These dialects have no `LIMIT`, so every statement here
carries `TOP (1000)`, Paradime's row cap. Replace `SalesDB`, `dbo` and `orders` with real names.

`INFORMATION_SCHEMA` belongs to one database: qualify it as `[database].INFORMATION_SCHEMA.X`.

## Databases

```sql
select top (1000) d.name, d.create_date
from sys.databases d
order by d.name
```

## Schemas in a database

```sql
select top (1000) s.schema_name, s.schema_owner
from [SalesDB].INFORMATION_SCHEMA.SCHEMATA s
order by s.schema_name
```

## Tables and views in a schema

```sql
select top (1000) t.table_schema, t.table_name, t.table_type
from [SalesDB].INFORMATION_SCHEMA.TABLES t
where t.table_schema = 'dbo'
order by t.table_name
```

## Columns of a table

```sql
select top (1000) c.column_name, c.data_type, c.character_maximum_length,
       c.numeric_precision, c.numeric_scale, c.is_nullable, c.ordinal_position
from [SalesDB].INFORMATION_SCHEMA.COLUMNS c
where c.table_schema = 'dbo'
  and c.table_name = 'orders'
order by c.ordinal_position
```

## Row counts (SQL Server)

```sql
select top (1000) s.name as schema_name, t.name as table_name, sum(p.rows) as row_count
from [SalesDB].sys.tables t
join [SalesDB].sys.schemas s on s.schema_id = t.schema_id
join [SalesDB].sys.partitions p on p.object_id = t.object_id
where p.index_id in (0, 1)
  and s.name = 'dbo'
group by s.name, t.name
order by row_count desc
```

This is for SQL Server. On Microsoft Fabric, confirm in Fabric's documentation that
`sys.partitions` is available before relying on it; otherwise use a filtered `count(*)`.

## Notes

- Whether names are case-sensitive depends on the database collation. Use the case the catalog returns.
- `SELECT ... INTO` creates a table. It is a write, even though the guard reads it as a `SELECT`.
