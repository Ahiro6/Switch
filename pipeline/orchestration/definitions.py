"""Dagster entry point:  dagster dev -m pipeline.orchestration.definitions"""

from dagster import AssetSelection, Definitions, define_asset_job
from dagster_dbt import DbtCliResource

from .assets import (
    bronze_reference, bronze_sales, bronze_survey, dbt_project, gold_parquet, postgres_gold, switch_dbt_assets,
)

bronze_backfill = define_asset_job("bronze_backfill", selection=AssetSelection.assets(bronze_sales), description="Ingest sales for one or more file-months (use the partition selector / backfill).")
build_all = define_asset_job(
    "build_all",
    selection=AssetSelection.all() - AssetSelection.assets(bronze_sales),
    description="Reference + survey Bronze, all dbt models and tests, Gold Parquet, Postgres load.",
)

defs = Definitions(
    assets=[bronze_sales, bronze_reference, bronze_survey, switch_dbt_assets, gold_parquet, postgres_gold],
    jobs=[bronze_backfill, build_all],
    resources={"dbt": DbtCliResource(project_dir=dbt_project)},
)
