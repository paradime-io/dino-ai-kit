# dlt sources, incremental loading and write dispositions

Sources: dltHub's tutorials (REST API, SQL database, filesystem), its pages on incremental loading, cursors, state and naming, and Paradime's guides "Using dlt in Paradime". Code below follows those pages; put each source into `source()` in `assets/pipeline_template.py`. Check the dlt version in `pyproject.toml` against https://dlthub.com/docs when a call does not match.

## Write dispositions

| `write_disposition` | Each run | Use for |
| - | - | - |
| `append` (the default) | Adds the rows | Event streams that never change. Re-running a load duplicates rows |
| `replace` | Replaces the table | Small reference tables |
| `merge` | Updates rows with the same `primary_key`, inserts the rest | Records that change (customers, orders, tickets). Needs a `primary_key` |

## REST API

`dlt init rest_api <destination>`. A declarative configuration: a client, defaults for every resource, and the resources (endpoints). An incremental parameter makes dlt send the last cursor value it saw.

```python
from dlt.sources.rest_api import rest_api_source

def source():
    return rest_api_source({
        "client": {
            "base_url": "https://api.example.com/v1/",
            # A token from an environment variable, set in Paradime, for example:
            # "auth": {"type": "bearer", "token": dlt.secrets["sources.example.api_token"]},
        },
        "resource_defaults": {
            "primary_key": "id",
            "write_disposition": "merge",
            "endpoint": {"params": {"per_page": 100}},
        },
        "resources": [
            {
                "name": "tickets",
                "endpoint": {
                    "path": "tickets",
                    "params": {
                        "updated_since": {
                            "type": "incremental",
                            "cursor_path": "updated_at",
                            "initial_value": "2026-01-01T00:00:00Z",
                        },
                    },
                },
            },
        ],
    })
```

`dlt.secrets["sources.example.api_token"]` reads the environment variable `SOURCES__EXAMPLE__API_TOKEN`. Check the API's pagination and authentication in dlt's REST API source page; dlt detects common pagination styles on its own.

## SQL database

`dlt init sql_database <destination>`. The source database's credentials are the `[sources.sql_database.credentials]` section, so as environment variables either one connection string in `SOURCES__SQL_DATABASE__CREDENTIALS` or one variable per field (`SOURCES__SQL_DATABASE__CREDENTIALS__HOST`, `...__USERNAME`, `...__PASSWORD`, `...__DATABASE`).

```python
import dlt
from dlt.sources.sql_database import sql_database

def source():
    src = sql_database().with_resources("customers", "orders")
    src.customers.apply_hints(write_disposition="merge", primary_key="customer_id")
    src.orders.apply_hints(
        write_disposition="merge",
        primary_key="order_id",
        incremental=dlt.sources.incremental("updated_at"),
    )
    return src
```

The first run loads each table in full; later runs load only rows whose `updated_at` is past the last value seen.

## Files in cloud storage

`dlt init filesystem <destination>`. Bucket credentials are environment variables (`SOURCES__FILESYSTEM__CREDENTIALS__...`).

```python
from dlt.sources.filesystem import filesystem, read_csv

def source():
    files = filesystem(bucket_url="s3://acme-exports/daily/", file_glob="orders_*.csv")
    return (files | read_csv()).with_name("orders")
```

`read_jsonl` and `read_parquet` read the other formats.

## A verified source

`dlt init <source> <destination>` copies the source's code into `python_dlt/` (for example `google_sheets`, `hubspot`, `stripe_analytics`, `salesforce`, `notion`, `airtable`, `asana`, `jira`; the name to pass is on each source's page). Each source's page lists its credentials and resources: https://dlthub.com/docs/dlt-ecosystem/verified-sources. Paradime's guide "Ingest Google Sheets into Snowflake with dltHub" walks the Google Sheets one end to end, including a service account key stored base64-encoded in an environment variable.

## A custom resource

For an API or system with no source, a resource is a function that yields records. An incremental argument receives the last value from dlt's state.

```python
import dlt

@dlt.resource(primary_key="id", write_disposition="merge")
def invoices(updated_at=dlt.sources.incremental("updated_at", initial_value="2026-01-01T00:00:00Z")):
    for page in fetch_invoice_pages(since=updated_at.start_value):  # your own client code
        yield page

def source():
    return invoices
```

## State across Bolt runs

Each Bolt run starts from a fresh checkout, so the pipeline's working directory is empty. dlt saves its state, incremental cursors included, in a `_dlt_pipeline_state` table in the destination dataset and restores it on a clean start. It finds the state by pipeline name, destination and dataset: keep all three stable, and a development run (a different dataset) never moves production's cursor.

To reload from scratch, drop the destination dataset (after the user approves) or change the pipeline name on purpose.

## What the tables look like

- Names are converted to lowercase snake case (`OrderID` becomes `order_id`).
- Every row gets a unique `_dlt_id`; rows of root tables also get `_dlt_load_id`, which ties them to a load.
- Nested lists become child tables named `<parent>__<field>`, joined to the parent row by `_dlt_parent_id`.
- dlt adds `_dlt_loads`, `_dlt_version` and `_dlt_pipeline_state` to the dataset; leave them out of `sources.yml`.
