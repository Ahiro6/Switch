"""End-to-end: raw files -> Bronze -> dbt (Silver/Gold + tests) -> checks against the hidden ground truth.

Runs on a small dataset in a temp dir. The Postgres step runs only if PG_TEST_DSN is set.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import duckdb
import numpy as np
import pytest

from pipeline import bronze
from pipeline.lake import Lake
from pipeline.mockgen import config as C
from pipeline.mockgen.__main__ import generate

DBT_DIR = Path(__file__).resolve().parents[1] / "pipeline" / "dbt_switch"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("e2e")
    cfg = C.Config(seed=11, start="2025-01-01", end="2025-06-30", stores_per_chain=4, n_respondents=800)
    generate(cfg, d / "lake" / "raw", d / "truth.json")
    lake = Lake(str(d / "lake"))
    for m in bronze.available_months(lake):
        bronze.ingest_sales_month(lake, m)
    bronze.ingest_reference(lake)
    bronze.ingest_survey(lake)
    wh = str(d / "wh.duckdb")
    env = {**os.environ, "LAKE_URI": str(d / "lake"), "WAREHOUSE_PATH": wh, "DBT_SEND_ANONYMOUS_USAGE_STATS": "False"}
    r = subprocess.run(
        [sys.executable, "-m", "dbt.cli.main", "build", "--profiles-dir", str(DBT_DIR), "--project-dir", str(DBT_DIR),
         "--target-path", str(d / "target"), "--log-path", str(d / "logs")],
        env=env, capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1000:]  # includes all dbt data tests
    return dict(wh=wh, truth=json.loads((d / "truth.json").read_text()), lake=lake)


def q(built, sql):
    return duckdb.connect(built["wh"], read_only=True).execute(sql).fetchall()


def test_every_injected_issue_is_caught(built):
    inj = built["truth"]["injected_issues"]
    rej = dict(q(built, "select reject_reason, count(*) from silver.slv_sales_rejects group by 1"))
    assert rej["duplicate"] == inj["dup"]
    assert rej["missing_store_id"] == inj["null_store"]
    returns, outliers = q(built, "select sum(is_return::int), sum(is_outlier::int) from silver.slv_sales")[0]
    assert returns == inj["returns"]
    assert abs(outliers - inj["outliers"]) <= max(3, 0.1 * inj["outliers"])
    bad = q(built, "select count(*) from silver.slv_survey_rejects where reject_reason = 'rating_out_of_range'")[0][0]
    assert bad == inj["out_of_range_ratings"]
    assert q(built, "select count(*) from silver.slv_respondents")[0][0] == 800  # duplicates removed


def test_gold_shape_and_promo_lift(built):
    assert q(built, "select count(*) from gold.dim_product")[0][0] == 44
    lift = q(built, "select promo_lift from gold.mart_promo_effect where scope = 'overall'")[0][0]
    assert lift == pytest.approx(built["truth"]["promo_lift"], rel=0.15)


def test_survey_vs_sales_gap_recovers_hidden_delta(built):
    rows = q(built, "select product_id, log_gap_ratio from gold.mart_survey_vs_sales_gap where ranged_store_days > 500")
    delta = dict(zip(built["truth"]["products"], built["truth"]["delta"]))
    assert len(rows) >= 25
    corr = np.corrcoef([r[1] for r in rows], [delta[r[0]] for r in rows])[0, 1]
    assert corr > 0.6


def test_bronze_keeps_raw_text_and_lineage(built):
    con = built["lake"].connect()
    cols = {r[0] for r in con.execute(f"describe select * from read_parquet('{built['lake'].path('bronze','sales','*','*','data.parquet')}', union_by_name=true)").fetchall()}
    assert {"_source_file", "_row_number", "_ingested_at", "_chain_slug", "_file_month"} <= cols
    price = con.execute(f"select unit_price from read_parquet('{built['lake'].path('bronze','sales','chain_slug=pick_n_pay','*','data.parquet')}') where unit_price like 'R%' limit 1").fetchone()
    assert price is not None  # raw "R12,49" style preserved, not cleaned


@pytest.mark.skipif(not os.environ.get("PG_TEST_DSN"), reason="set PG_TEST_DSN to test the Postgres load")
def test_postgres_load(built):
    import psycopg
    from pipeline.serving.postgres import load_gold_to_postgres

    counts = load_gold_to_postgres(built["wh"], os.environ["PG_TEST_DSN"], schema="gold_test")
    with psycopg.connect(os.environ["PG_TEST_DSN"]) as pg:
        n = pg.execute("select count(*) from gold_test.fct_sales_daily").fetchone()[0]
    assert n == counts["fct_sales_daily"] > 0
