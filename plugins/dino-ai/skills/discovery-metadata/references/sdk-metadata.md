# SDK metadata module: dbt artifacts in a local DuckDB

An optional alternative to the Discovery API. The `paradime-io` SDK (4.18.0 or later for this
module, Python 3.11+, `pip install paradime-io`) downloads the dbt artifacts of one Bolt
schedule, loads them into a local DuckDB database, and answers from there. Results of custom
SQL come back as polars DataFrames. DuckDB and polars install with the SDK.

Use it when the user wants SQL over run results, wants a persistent local copy, or the API key
has no Discovery API Viewer capability. It works per **schedule name**, not per environment, so
ask which Bolt schedule to read (the `bolt-pipeline-status` skill lists them).

Source freshness comes from the schedule that runs `dbt source freshness`, which is often a
different schedule from the main dbt run.

## Setup

```python
import os
from paradime import Paradime

client = Paradime(
    api_endpoint=os.environ["PARADIME_API_ENDPOINT"],
    api_secret=os.environ["PARADIME_API_SECRET"],
    workspace_uid=os.environ["PARADIME_WORKSPACE_UID"],
)
metadata = client.metadata
```

Read credentials from the environment. Never write them into the script. A legacy workspace key
passes `api_key=` as well. Call `metadata.close()` when done.

## Methods

Every method takes the schedule name first.

| Method | Returns |
| - | - |
| `get_model_health(schedule_name)` | every model: `status`, `health_status` (Healthy, Warning, Critical), `total_tests`, `failed_tests`, `execution_time` |
| `get_failing_models(schedule_name)` | models with failed tests |
| `get_slowest_models(schedule_name, limit=10)` | slowest models |
| `get_test_results(schedule_name, failed_only=False)` | test results with `test_name`, `status`, `depends_on_nodes` |
| `get_source_freshness(schedule_name)` | `source_name`, `table_name`, `freshness_status`, `max_loaded_at`, `hours_since_load` |
| `get_seed_data`, `get_snapshot_data`, `get_test_data`, `get_exposure_data` `(schedule_name)` | per-resource detail |
| `get_health_dashboard(schedule_name)` | totals: `total_models`, `healthy_models`, `warning_models`, `critical_models`, `avg_execution_time`, `test_success_rate` |
| `get_performance_summary(schedule_name, days=7)` | `average_execution_time`, `success_rate`, `slowest_models` |
| `get_upstream_health(model_name, schedule_name, max_depth=10)` | upstream models with `level`, `health_status`, `status` |
| `get_downstream_impact(model_name, schedule_name, max_depth=10)` | `critical_models`, `warning_models`, `potentially_affected` |
| `get_dependency_graph_cached(schedule_name)` | dict keyed by `unique_id` with `name`, `parents`, `children` |
| `get_model_health_stream(schedule_name, batch_size=100)` | models in batches |
| `query(schedule_name, include_models=True, include_tests=True, include_sources=True)` | one combined response |
| `query_sql(sql, schedule_name, parameters=None)` | custom SQL, a `polars.DataFrame` |
| `refresh_metadata(schedule_name)`, `clear_cache(schedule_name=None)` | reload from Bolt, drop the cache |

## Custom SQL

`query_sql` runs against the local DuckDB, not the warehouse, so the `sql-query` skill's guard
and row cap do not apply to it. Pass values as `?` parameters.

```python
sql = """
    SELECT schema_name, COUNT(*) AS model_count, AVG(execution_time) AS avg_execution_time
    FROM dbt_run_results
    WHERE schedule_name = ? AND resource_type = 'model'
    GROUP BY schema_name
    ORDER BY avg_execution_time DESC
"""
frame = metadata.query_sql(sql, "daily_production_run", ["daily_production_run"])
for row in frame.iter_rows(named=True):
    print(row["schema_name"], row["model_count"], row["avg_execution_time"])
```

Tables:

| Table or view | Holds |
| - | - |
| `dbt_run_results` | one row per executed resource: `unique_id`, `name`, `resource_type`, `status` (`success`, `error`, `fail`, `skipped`), `execution_time`, `executed_at`, `schedule_name`, `depends_on`, `error_message`, `schema_name`, `database_name`, `materialized_type`, `description`, `tags`, `meta`, `owner`, `compiled_sql`, `raw_sql`, `columns`, `children_l1`, `parents_models`, `parents_sources` |
| `dbt_source_freshness_results` | `unique_id`, `source_name`, `table_name`, `schedule_name`, `freshness_status`, `max_loaded_at`, `snapshotted_at`, `hours_since_load`, `error_after_hours`, `warn_after_hours`, `database`, `schema_name`, `description`, `meta`, `tags` |
| `model_metadata` | from `manifest.json`: `unique_id`, `name`, `depends_on`, `config`, `tags`, `meta`, `description`, `columns`, `parents`, `children`, `original_file_path` |
| `dbt_test_data`, `dbt_seed_data`, `dbt_snapshot_data`, `dbt_exposure_data` | per-resource detail |
| `models_with_tests` (view) | model health with `total_tests`, `failed_tests`, `health_status` |
| `latest_model_results` (view) | most recent result per model |
| `dashboard_metrics` (view) | the totals `get_health_dashboard` returns |

## Persistent database

The default database is in memory. To keep it between sessions:

```python
from paradime.apis.metadata.client import MetadataClient

metadata = MetadataClient(
    bolt_client=client.bolt,
    db_connection="./metadata.duckdb",
    cache_ttl_seconds=600,
)
```

The file holds compiled SQL, descriptions and owners from the project. Keep it out of git
(add `*.duckdb` to `.gitignore`).
