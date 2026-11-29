# SQL dialect reference for bounded read queries

Only the differences that matter when writing a small, filtered, read-only query. When
something is not listed for an engine, check that engine's documentation instead of assuming
it matches a neighbour.

Pass the engine to the guard with `--dialect`. For SQL Server and Microsoft Fabric the value
must be `tsql`, `sqlserver`, `fabric` or `synapse`, because those have no `LIMIT` clause and the
guard must not append one. For the other engines the guard appends `LIMIT n`, which all of
them accept.

## At a glance

| Engine | Object name | Quote an identifier | Limit rows |
| - | - | - | - |
| Snowflake | `DATABASE.SCHEMA.TABLE` | `"double quotes"` | `LIMIT n` |
| BigQuery | `project.dataset.table` | `` `backticks` `` | `LIMIT n` |
| Databricks | `catalog.schema.table` | `` `backticks` `` | `LIMIT n` |
| Redshift | `database.schema.table` | `"double quotes"` | `LIMIT n` |
| Trino | `catalog.schema.table` | `"double quotes"` | `LIMIT n` |
| ClickHouse | `database.table` | `` `backticks` `` or `"double quotes"` | `LIMIT n` |
| SQL Server, Fabric | `database.schema.table` | `[brackets]` | `SELECT TOP (n) ...` |
| DuckDB | `schema.table` (or `database.schema.table`) | `"double quotes"` | `LIMIT n` |

## Snowflake

- Unquoted identifiers are stored and matched in upper case. A name created inside double
  quotes keeps its case and must be quoted exactly from then on (`"My_Table"`).
- Truncate a date: `DATE_TRUNC('month', order_ts)`.
- Now: `CURRENT_TIMESTAMP()`; today: `CURRENT_DATE()`.
- Last 7 days: `order_date >= DATEADD(day, -7, CURRENT_DATE())`.
- Sample: `FROM t SAMPLE (1)` reads about 1 percent of rows; `FROM t SAMPLE (1000 ROWS)` a fixed number.
- `LIMIT` stops the result, but a query without a filter can still scan the whole table.

## BigQuery

- Quote the full path with backticks when the project id has a hyphen: `` `my-project.sales.orders` ``.
- Truncate: `DATE_TRUNC(order_date, MONTH)` for a `DATE`, `TIMESTAMP_TRUNC(order_ts, DAY)` for a
  `TIMESTAMP`. The column comes first and the unit is not quoted.
- Now: `CURRENT_TIMESTAMP()`; today: `CURRENT_DATE()`.
- Last 7 days: `order_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)`.
- Sample: `FROM t TABLESAMPLE SYSTEM (1 PERCENT)`.
- `LIMIT` does not reduce the bytes scanned, and on-demand pricing bills by bytes scanned.
  Select only the columns needed and always filter on the partition column of a partitioned table.

## Databricks

- Tables in Unity Catalog are `catalog.schema.table`. Unquoted names are case-insensitive.
- Truncate: `date_trunc('MONTH', order_ts)`.
- Now: `current_timestamp()`; today: `current_date()`.
- Last 7 days: `order_date >= date_sub(current_date(), 7)`.
- Sample: `FROM t TABLESAMPLE (1 PERCENT)` or `FROM t TABLESAMPLE (1000 ROWS)`.

## Redshift

- Unquoted identifiers are folded to lower case.
- Truncate: `DATE_TRUNC('month', order_ts)`.
- Now: `GETDATE()` or `SYSDATE`; today: `CURRENT_DATE`.
- Last 7 days: `order_date >= DATEADD(day, -7, CURRENT_DATE)`.
- Sample: there is no `TABLESAMPLE`. Use `WHERE RANDOM() < 0.01`, which still scans the table,
  so combine it with a date filter.
- `SELECT ... INTO new_table` creates a table. It is a write even though it starts with `SELECT`.

## Trino

- Every table is addressed through a catalog: `catalog.schema.table`. Unquoted names are
  case-insensitive.
- Truncate: `date_trunc('month', order_ts)`.
- Now: `current_timestamp`; today: `current_date` (no parentheses).
- Last 7 days: `order_date >= date_add('day', -7, current_date)`.
- Sample: `FROM t TABLESAMPLE BERNOULLI (1)` samples rows; `TABLESAMPLE SYSTEM (1)` samples
  whole data splits and is cheaper but coarser.
- String literals use single quotes only; double quotes always mean an identifier.

## ClickHouse

- Names are case-sensitive, including function names such as `toStartOfMonth`.
- There are no schemas inside a database: tables are `database.table`.
- Truncate: `toStartOfMonth(order_ts)`, `toStartOfDay(order_ts)`, `toStartOfHour(order_ts)`.
- Now: `now()`; today: `today()`.
- Last 7 days: `order_date >= today() - 7`.
- Sample: `FROM t SAMPLE 0.01` works only on tables created with a `SAMPLE BY` key. Otherwise
  filter on a date and limit.
- Filter on the leading columns of the table's sorting key where you can; that is what lets
  ClickHouse skip data.

## SQL Server and Microsoft Fabric

- No `LIMIT`. Use `SELECT TOP (100) col_a, col_b FROM ...`, with an `ORDER BY` to make the rows a
  defined set. The guard adds nothing for these dialects: it warns when `TOP` is missing, and
  Paradime's 1,000-row cap is the only other bound.
- Quote identifiers with square brackets: `[Sales DB].[dbo].[Order Items]`.
- Truncate to month in a way that works on every version:
  `DATEFROMPARTS(YEAR(order_ts), MONTH(order_ts), 1)`. To day: `CAST(order_ts AS date)`.
  `DATETRUNC(month, order_ts)` exists on SQL Server 2022 and later.
- Now: `SYSDATETIME()` or `GETDATE()`; UTC: `SYSUTCDATETIME()`.
- Last 7 days: `order_date >= DATEADD(day, -7, CAST(GETDATE() AS date))`.
- Sample (SQL Server): `FROM t TABLESAMPLE (1 PERCENT)`, on tables only, not views. Check
  Fabric's documentation before using it there.
- `SELECT ... INTO new_table` creates a table. It is a write even though it starts with `SELECT`.

## DuckDB

- Unquoted names are case-insensitive.
- Truncate: `date_trunc('month', order_ts)`.
- Now: `current_timestamp` or `now()`; today: `current_date`.
- Last 7 days: `order_date >= current_date - INTERVAL 7 DAY`.
- Sample: `FROM t USING SAMPLE 1%` or `FROM t USING SAMPLE 1000 ROWS`.
- In Paradime, DuckDB's metadata tool is available in the Code IDE copilot only, not to agents,
  and the MCP `run_sql_query` docs do not list DuckDB. Confirm that a query route exists for
  the workspace before promising a result.

## The same question in each dialect

"Orders per day for the last 7 days."

```sql
-- Snowflake
select order_date, count(*) as orders
from analytics.prod.fct_orders
where order_date >= dateadd(day, -7, current_date())
group by order_date
order by order_date
limit 100

-- BigQuery
select order_date, count(*) as orders
from `my-project.prod.fct_orders`
where order_date >= date_sub(current_date(), interval 7 day)
group by order_date
order by order_date
limit 100

-- SQL Server, Microsoft Fabric
select top (100) order_date, count(*) as orders
from analytics.prod.fct_orders
where order_date >= dateadd(day, -7, cast(getdate() as date))
group by order_date
order by order_date
```
