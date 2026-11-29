"""<Source> to <warehouse> with dlt, run by Paradime Bolt.

Credentials come only from environment variables set in Paradime
(Settings > Environment Variables, Code IDE and Bolt sections), named the way
dlt expects: SOURCES__<SOURCE>__..., DESTINATION__<DESTINATION>__CREDENTIALS__...
Nothing secret is in this file or in .dlt/.

Run in development:  poetry run python python_dlt/<name>_pipeline.py
Run in Bolt:          poetry env use python3 && poetry install && poetry run python python_dlt/<name>_pipeline.py
"""
import os

import dlt

PIPELINE_NAME = "<name>_pipeline"  # dlt finds its saved state by this name: do not change it
PRODUCTION_DATASET = "<name>_raw"  # the schema dbt's sources.yml points at


def dataset_name() -> str:
    """Production dataset in Bolt, a prefixed development dataset everywhere else."""
    if os.getenv("PARADIME_SCHEDULE_RUN_ID"):  # set by Bolt on scheduled runs
        return PRODUCTION_DATASET
    prefix = os.getenv("DEV_SCHEMA_PREFIX")  # set by the user in the Code IDE section only
    if not prefix:
        raise SystemExit(
            "Set DEV_SCHEMA_PREFIX in Paradime (Settings > Environment Variables > Code IDE) "
            "so development loads do not write to the production dataset."
        )
    return f"{prefix}_{PRODUCTION_DATASET}"


def source():
    """Return the dlt source or resources to load. See references/sources.md."""
    raise NotImplementedError("Replace with rest_api_source(...), sql_database(...) or a verified source")


def main() -> None:
    pipeline = dlt.pipeline(
        pipeline_name=PIPELINE_NAME,
        destination="<destination>",  # snowflake, bigquery, databricks, redshift, postgres, motherduck
        dataset_name=dataset_name(),
    )
    load_info = pipeline.run(source())
    # Shows in the Bolt run log: packages, tables and rows loaded.
    print(load_info)
    print(pipeline.last_trace.last_normalize_info)


if __name__ == "__main__":
    main()
