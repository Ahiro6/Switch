"""Load Gold tables from DuckDB into Postgres (the serving database the API reads).

Each table is loaded into `<table>_new` with COPY and swapped in inside one transaction, so readers never see
a half-loaded table. Re-running is idempotent.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import duckdb
import psycopg

from .export import GOLD_TABLES

DEFAULT_DSN = "postgresql://switch:switch@localhost:5432/switch_serving"
NULL_MARK = "__NULL__"

# Indexes the API will want. (Primary keys on dimensions, lookups on the big fact table.)
PRIMARY_KEYS = {
    "dim_date": ["date"], "dim_store": ["store_key"], "dim_product": ["product_id"],
    "dim_respondent": ["respondent_id"], "mart_product_leaderboard": ["product_id"],
    "mart_store_performance": ["store_key"], "fct_sales_daily": ["date", "store_key", "product_id"],
}
INDEXES = {
    "fct_sales_daily": [["product_id", "date"], ["store_key", "date"]],
    "mart_sales_monthly": [["product_id", "month"], ["chain", "month"]],
}


def pg_type(duck_type: str) -> str:
    t = duck_type.upper()
    if t.startswith("DECIMAL"):
        return t.replace("DECIMAL", "numeric")
    if t in ("HUGEINT", "UHUGEINT", "UBIGINT"):
        return "numeric(38,0)"
    if t.startswith("TIMESTAMP WITH TIME ZONE"):
        return "timestamptz"
    return {
        "INTEGER": "integer", "BIGINT": "bigint", "SMALLINT": "smallint", "TINYINT": "smallint",
        "DOUBLE": "double precision", "FLOAT": "real", "VARCHAR": "text", "DATE": "date",
        "BOOLEAN": "boolean", "TIMESTAMP": "timestamp",
    }[t]


def _ident(name: str) -> str:
    assert re.fullmatch(r"[a-z_][a-z0-9_]*", name), name
    return name


def load_gold_to_postgres(warehouse: str, dsn: str | None = None, tables: list[str] | None = None, schema: str = "gold") -> dict[str, int]:
    dsn = dsn or os.environ.get("PG_DSN", DEFAULT_DSN)
    duck = duckdb.connect(warehouse, read_only=True)
    loaded: dict[str, int] = {}
    schema = _ident(schema)
    with psycopg.connect(dsn) as pg, tempfile.TemporaryDirectory() as tmp:
        pg.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
        pg.execute(
            f"CREATE TABLE IF NOT EXISTS {schema}._load_log (table_name text primary key, row_count bigint, loaded_at timestamptz)"
        )
        for t in tables or GOLD_TABLES:
            t = _ident(t)
            cols = duck.execute(f"DESCRIBE gold.{t}").fetchall()  # name, type, ...
            ddl = ", ".join(f'"{c[0]}" {pg_type(c[1])}' for c in cols)
            csv = Path(tmp) / f"{t}.csv"
            duck.execute(f"COPY (SELECT * FROM gold.{t}) TO '{csv}' (FORMAT csv, HEADER false, NULLSTR '{NULL_MARK}')")
            new = f"{t}_new"
            with pg.transaction():
                pg.execute(f"DROP TABLE IF EXISTS {schema}.{new}")
                pg.execute(f"CREATE TABLE {schema}.{new} ({ddl})")
                with pg.cursor() as cur, cur.copy(
                    f"COPY {schema}.{new} FROM STDIN WITH (FORMAT csv, NULL '{NULL_MARK}')"
                ) as copy, open(csv, "rb") as fh:
                    while chunk := fh.read(1 << 20):
                        copy.write(chunk)
                pg.execute(f"DROP TABLE IF EXISTS {schema}.{t}")
                pg.execute(f"ALTER TABLE {schema}.{new} RENAME TO {t}")
                if t in PRIMARY_KEYS:
                    pg.execute(f"ALTER TABLE {schema}.{t} ADD PRIMARY KEY ({', '.join(PRIMARY_KEYS[t])})")
                for i, idx in enumerate(INDEXES.get(t, [])):
                    pg.execute(f"CREATE INDEX {t}_idx{i} ON {schema}.{t} ({', '.join(idx)})")
                n = duck.execute(f"SELECT count(*) FROM gold.{t}").fetchone()[0]
                pg.execute(
                    f"INSERT INTO {schema}._load_log VALUES (%s, %s, now()) "
                    f"ON CONFLICT (table_name) DO UPDATE SET row_count = excluded.row_count, loaded_at = excluded.loaded_at",
                    (t, n),
                )
            loaded[t] = n
    return loaded
