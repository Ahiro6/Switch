"""Dagster assets: raw -> Bronze (Python) -> Silver/Gold (dbt on DuckDB) -> Gold Parquet + Postgres."""


import os
from pathlib import Path

from dagster import (
    AssetExecutionContext,
    AssetKey,
    MaterializeResult,
    MetadataValue,
    MonthlyPartitionsDefinition,
    asset,
)
from dagster_dbt import DagsterDbtTranslator, DbtCliResource, DbtProject, dbt_assets

from .. import bronze
from ..lake import Lake
from ..serving.export import GOLD_TABLES, export_gold_parquet
from ..serving.postgres import load_gold_to_postgres

REPO_ROOT = Path(__file__).resolve().parents[2]
DBT_DIR = REPO_ROOT / "pipeline" / "dbt_switch"


# dbt runs with its own working directory, so hand it absolute defaults through the environment
os.environ.setdefault("LAKE_URI", str(REPO_ROOT / "data" / "lake"))
os.environ.setdefault("WAREHOUSE_PATH", str(REPO_ROOT / "data" / "warehouse.duckdb"))
os.environ.setdefault("DBT_SEND_ANONYMOUS_USAGE_STATS", "False")


def warehouse_path() -> str:
    return os.environ.get("WAREHOUSE_PATH", str(REPO_ROOT / "data" / "warehouse.duckdb"))


# File-months present in the raw data: Jul 2024 .. Nov 2026
MONTHS = MonthlyPartitionsDefinition(start_date="2024-07-01", end_date="2026-12-01")

# ---- Bronze ----------------------------------------------------------------------------------------

@asset(partitions_def=MONTHS, group_name="bronze", kinds={"python", "parquet"},
       description="Raw sales CSVs for one file-month, copied to Parquet as-is with lineage columns.")
def bronze_sales(context: AssetExecutionContext) -> MaterializeResult:
    month = context.partition_key[:7]
    res = bronze.ingest_sales_month(Lake(), month)
    return MaterializeResult(metadata={"files": res.files, "rows": res.rows, "month": month})


@asset(group_name="bronze", kinds={"python", "parquet"},
       description="Store master, product master, weather and promo calendar as raw Parquet.")
def bronze_reference() -> MaterializeResult:
    res = bronze.ingest_reference(Lake())
    return MaterializeResult(metadata={"files": res.files, "rows": res.rows})


@asset(group_name="bronze", kinds={"python", "parquet"}, description="Survey respondents, ratings and choices as raw Parquet.")
def bronze_survey() -> MaterializeResult:
    res = bronze.ingest_survey(Lake())
    return MaterializeResult(metadata={"files": res.files, "rows": res.rows})


# ---- Silver + Gold (dbt) ---------------------------------------------------------------------------

dbt_project = DbtProject(project_dir=DBT_DIR, profiles_dir=DBT_DIR)
dbt_project.prepare_if_dev()

_BRONZE_PARENTS = {
    "brz_sales": ["bronze_sales"],
    "brz_stores": ["bronze_reference"], "brz_products": ["bronze_reference"],
    "brz_weather": ["bronze_reference"], "brz_promotions": ["bronze_reference"],
    "brz_respondents": ["bronze_survey"], "brz_ratings": ["bronze_survey"], "brz_choices": ["bronze_survey"],
}


class SwitchTranslator(DagsterDbtTranslator):
    """Puts models in groups by layer and wires each bronze view to the Python ingestion asset that feeds it."""

    def get_asset_spec(self, manifest, unique_id, project):
        spec = super().get_asset_spec(manifest, unique_id, project)
        node = manifest["nodes"].get(unique_id, {})
        name = node.get("name", "")
        extra = {}
        if name in _BRONZE_PARENTS:
            extra["deps"] = [AssetKey(k) for k in _BRONZE_PARENTS[name]]
        layer = "bronze" if name.startswith("brz_") else "silver" if name.startswith(("slv_", "stg_", "chain_map")) else "gold"
        return spec.replace_attributes(group_name=layer, **extra) if extra else spec.replace_attributes(group_name=layer)


@dbt_assets(manifest=dbt_project.manifest_path, dagster_dbt_translator=SwitchTranslator(), project=dbt_project)
def switch_dbt_assets(context: AssetExecutionContext, dbt: DbtCliResource):
    # `build` = seeds + models + tests, in dependency order
    yield from dbt.cli(["build"], context=context).stream()


def _gold_keys() -> list[AssetKey]:
    return [k for k in switch_dbt_assets.keys if k.path[-1] in GOLD_TABLES]


# ---- Serving ---------------------------------------------------------------------------------------

@asset(deps=_gold_keys(), group_name="serving", kinds={"duckdb", "parquet"},
       description="Gold tables exported as Parquet into the gold layer (bucket/dir).")
def gold_parquet() -> MaterializeResult:
    counts = export_gold_parquet(Lake(), warehouse_path())
    return MaterializeResult(metadata={"rows": MetadataValue.json(counts)})


@asset(deps=_gold_keys(), group_name="serving", kinds={"duckdb", "postgres"},
       description="Gold tables loaded into Postgres (swap-in per table) for the API.")
def postgres_gold() -> MaterializeResult:
    counts = load_gold_to_postgres(warehouse_path())
    return MaterializeResult(metadata={"rows": MetadataValue.json(counts)})
