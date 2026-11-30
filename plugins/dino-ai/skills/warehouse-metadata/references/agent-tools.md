# DinoAI warehouse metadata tools, by warehouse

The tool ids a DinoAI agent has for the connected warehouse, from the Paradime Tools Reference
(https://docs.paradime.io/products/dino-ai/programmable-agents/tools-reference) and the
warehouse tool pages. A tool exists for an agent only when the workspace is connected to that
warehouse. They inspect metadata, not table contents (MongoDB's find, count and aggregate are
the exception). These ids are also what goes in the `tools.list` allowlist of an agent's YAML.

Name the tool id in the message you send with `dino_agent.py run`, so the agent goes straight
to it. The docs do not list the tools' argument names: describe the object in words
("database ANALYTICS, schema PROD") and let the agent fill them in.

## Snowflake

| Tool id | Returns |
| - | - |
| `list_all_snowflake_databases` | all databases in the account |
| `list_all_schemas_in_snowflake_database` | schemas of one database |
| `list_all_tables_in_snowflake_schema` | tables of one database and schema, with row counts, size in bytes and creation timestamps |
| `list_all_columns_in_snowflake_table` | column names, types and comments, from `DESCRIBE TABLE` |
| `get_snowflake_query_performance_stats` | performance of one query by its ID: see `query-performance.md` |

Identifiers are normalised to upper case. Give `DATABASE.SCHEMA.TABLE`.

## BigQuery

| Tool id | Returns |
| - | - |
| `list_all_bigquery_projects_and_datasets` | all projects and their datasets |
| `list_all_tables_in_bigquery_dataset` | tables of one project and dataset |
| `list_all_columns_in_bigquery_table` | column names, types, modes, descriptions and nested fields |
| `get_bigquery_query_performance_stats` | performance of one job by its ID: see `query-performance.md` |

Give `project.dataset.table`. The docs do not say that the table listing returns row counts or
sizes; use `bigquery.md` for those.

## Amazon Redshift

| Tool id | Returns |
| - | - |
| `list_all_redshift_databases` | all non-template databases |
| `list_all_schemas_in_redshift_database` | schemas of one database, without `pg_*` and `information_schema` |
| `list_all_tables_in_redshift_schema` | base tables of one database and schema, with descriptions from `pg_catalog` |
| `list_all_columns_in_redshift_table` | column names, data types and descriptions, in ordinal order |

Identifiers are normalised to lower case. Base tables only: views are not listed.

## Trino

| Tool id | Returns |
| - | - |
| `list_all_trino_databases` | all catalogs, from `system.metadata.catalogs` |
| `list_all_schemas_in_trino_database` | schemas of one catalog, without `information_schema` and `pg_catalog` |
| `list_all_tables_in_trino_schema` | base tables of one catalog and schema, with table comments |
| `list_all_columns_in_trino_table` | column names, data types and comments, in ordinal order |

"Database" in the tool names means a Trino catalog. Identifiers are normalised to lower case.

## Databricks

| Tool id | Returns |
| - | - |
| `list_all_databricks_databases` | all catalogs |
| `list_all_schemas_in_databricks_database` | schemas of one catalog |
| `list_all_tables_in_databricks_schema` | tables of one catalog and schema |
| `list_all_columns_in_databricks_table` | column names, data types and comments, from `DESCRIBE TABLE` |

"Database" in the tool names means a Unity Catalog catalog. Identifiers are normalised to lower case.

## SQL Server

| Tool id | Returns |
| - | - |
| `list_all_sqlserver_databases` | user databases (system databases excluded) |
| `list_all_schemas_in_sqlserver_database` | schemas of one database, without `INFORMATION_SCHEMA`, `SYS` and `GUEST` |
| `list_all_tables_in_sqlserver_schema` | base tables of one database and schema |
| `list_all_columns_in_sqlserver_table` | column names, data types and ordinal positions |

Give plain names without brackets; the tool quotes them.

## Microsoft Fabric

| Tool id | Returns |
| - | - |
| `list_all_fabric_databases` | user databases of the Fabric Data Warehouse (system databases excluded) |
| `list_all_schemas_in_fabric_database` | schemas of one database, without `INFORMATION_SCHEMA`, `SYS` and `GUEST` |
| `list_all_tables_in_fabric_schema` | base tables of one database and schema |
| `list_all_columns_in_fabric_table` | column names, data types and descriptions |

## ClickHouse

| Tool id | Returns |
| - | - |
| `list_all_clickhouse_databases` | user databases (without `system`, `information_schema`, `INFORMATION_SCHEMA`) |
| `list_all_tables_in_clickhouse_database` | tables of one database, with descriptions |
| `list_all_columns_in_clickhouse_table` | column names, data types and descriptions, in table order |

ClickHouse has no schema level: database, then table. Names are case-sensitive, so give them exactly.

## MongoDB

| Tool id | Returns |
| - | - |
| `list_mongodb_databases` | the databases of the connected instance |
| `list_mongodb_collections` | the collections of one database |
| `mongodb_collection_schema` | a schema inferred by sampling documents: field types and schema drift |
| `mongodb_collection_indexes` | the indexes of a collection |
| `mongodb_db_stats` | storage and document statistics of a database |
| `mongodb_count` | the number of documents matching a filter |
| `mongodb_find` | documents matching a read-only find query |
| `mongodb_aggregate` | the result of a read-only aggregation pipeline |

All are read-only: pipeline stages that change data or run server-side code (`$out`, `$merge`,
`$function`) are always rejected. `mongodb_find` and `mongodb_aggregate` return documents, which
is data, not metadata: apply the `sql-query` skill's rules on limits and personal data to them.
An inferred schema comes from a sample, so a rare field can be missing from it.

## DuckDB

The DuckDB tool is available in the Code IDE copilot only, not to agents, so `dino_agent.py`
cannot reach it. Its operations, for a user working in the IDE:

| Operation | Returns |
| - | - |
| `list_all_duckdb_schemas` | schemas, without `information_schema` and `pg_catalog` |
| `list_all_tables_in_duckdb_schema` | tables and views of one schema, with name and type |
| `list_all_columns_in_duckdb_table` | column names, data types and ordinal positions |

## Related tools on every warehouse

| Tool id | Use |
| - | - |
| `run_sql_query` | runs SQL (the SQL Execution Tool, which a workspace admin enables). Only through the `sql-query` skill |
| `get_sql_query_result`, `cancel_sql_query` | Snowflake only: collect or stop a query that `run_sql_query` left running |
| `search_catalog` | finds dbt assets and connected BI or ingestion assets by name, description, tag or column |
| `get_node_details` | full details of one dbt node, including its columns |
