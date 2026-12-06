"""Bronze: copy raw source files into Parquet exactly as received (all columns VARCHAR) plus lineage columns.

No cleaning, no renaming, no typing happens here. Each output row carries:
  _source_file, _row_number (position within that file), _ingested_at, and for sales _chain_slug / _file_month.
Writes are idempotent: re-running a month rewrites that month's Parquet file for each chain.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .lake import Lake

REFERENCE_TABLES = ["stores", "products", "weather", "promotions"]
SURVEY_TABLES = ["respondents", "ratings", "choices"]


@dataclass
class BronzeResult:
    files: int
    rows: int


def _copy_csv_to_parquet(lake: Lake, con, src: str, dst: str, extra_sql: str = "") -> int:
    lake.ensure_parent(dst)
    con.execute(
        f"""
        COPY (
            SELECT * EXCLUDE (filename){extra_sql},
                   filename AS _source_file,
                   row_number() OVER () AS _row_number,
                   now() AS _ingested_at
            FROM read_csv('{src}', all_varchar=true, header=true, filename=true, quote='"', escape='"')
        ) TO '{dst}' (FORMAT parquet)
        """
    )
    return con.execute(f"SELECT count(*) FROM read_parquet('{dst}')").fetchone()[0]


def ingest_sales_month(lake: Lake, month: str) -> BronzeResult:
    """Ingest every chain's sales file for one file-month (YYYY-MM)."""
    assert re.fullmatch(r"\d{4}-\d{2}", month), month
    con = lake.connect()
    files = lake.glob(con, lake.path("raw", "sales", "*", f"sales_{month}.csv"))
    rows = 0
    for f in files:
        slug = f.rstrip("/").split("/")[-2]
        dst = lake.path("bronze", "sales", f"chain_slug={slug}", f"file_month={month}", "data.parquet")
        rows += _copy_csv_to_parquet(lake, con, f, dst, extra_sql=f", '{slug}' AS _chain_slug, '{month}' AS _file_month")
    return BronzeResult(len(files), rows)


def ingest_table_group(lake: Lake, group: str, names: list[str]) -> BronzeResult:
    folder = "reference" if group == "reference" else "survey"
    con = lake.connect()
    rows = 0
    for n in names:
        src = lake.path("raw", folder, f"{n}.csv")
        dst = lake.path("bronze", group, n, "data.parquet")
        rows += _copy_csv_to_parquet(lake, con, src, dst)
    return BronzeResult(len(names), rows)


def ingest_reference(lake: Lake) -> BronzeResult:
    return ingest_table_group(lake, "reference", REFERENCE_TABLES)


def ingest_survey(lake: Lake) -> BronzeResult:
    return ingest_table_group(lake, "survey", SURVEY_TABLES)


def available_months(lake: Lake) -> list[str]:
    con = lake.connect()
    found = lake.glob(con, lake.path("raw", "sales", "*", "sales_*.csv"))
    return sorted({m.group(1) for f in found if (m := re.search(r"sales_(\d{4}-\d{2})\.csv$", f))})
