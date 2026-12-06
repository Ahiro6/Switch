"""Gold -> Parquet in the gold layer (bucket/dir), so Gold also lives outside the DuckDB file."""

from __future__ import annotations

from ..lake import Lake

GOLD_TABLES = [
    "dim_date", "dim_store", "dim_product", "dim_respondent",
    "fct_sales_daily", "fct_survey_rating", "fct_survey_choice",
    "mart_product_leaderboard", "mart_store_performance", "mart_sales_monthly",
    "mart_promo_effect", "mart_survey_vs_sales_gap",
]


def export_gold_parquet(lake: Lake, warehouse: str, tables: list[str] | None = None) -> dict[str, int]:
    con = lake.connect(warehouse, read_only=True)
    counts = {}
    for t in tables or GOLD_TABLES:
        dst = lake.path("gold", t, "data.parquet")
        lake.ensure_parent(dst)
        con.execute(f"COPY (SELECT * FROM gold.{t}) TO '{dst}' (FORMAT parquet, COMPRESSION zstd)")
        counts[t] = con.execute(f"SELECT count(*) FROM gold.{t}").fetchone()[0]
    return counts
