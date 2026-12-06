"""Run the whole pipeline in-process (no Dagster UI):  python -m pipeline.run_local [--no-postgres] [--months 2025-01 2025-02]"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dagster import AssetSelection, materialize
from dagster_dbt import DbtCliResource

from . import bronze
from .lake import Lake


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-postgres", action="store_true", help="skip the Postgres load")
    ap.add_argument("--months", nargs="*", help="file-months to ingest (default: all found in raw)")
    a = ap.parse_args()

    os.environ.setdefault("DBT_SEND_ANONYMOUS_USAGE_STATS", "False")
    from .orchestration import assets as A

    months = a.months or bronze.available_months(Lake())
    print(f"Bronze: ingesting {len(months)} file-months")
    for m in months:
        r = materialize([A.bronze_sales], partition_key=f"{m}-01", raise_on_error=True)
        assert r.success
    rest = [A.bronze_reference, A.bronze_survey, A.switch_dbt_assets, A.gold_parquet]
    if not a.no_postgres:
        rest.append(A.postgres_gold)
    r = materialize(rest, resources={"dbt": DbtCliResource(project_dir=A.dbt_project)}, raise_on_error=True)
    sys.exit(0 if r.success else 1)


if __name__ == "__main__":
    main()
