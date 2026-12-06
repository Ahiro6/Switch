"""Storage abstraction: one code path for a local lake directory (dev/tests) or S3/MinIO (buckets).

Layers are `raw`, `bronze`, `silver`, `gold`.
  - Local:  LAKE_URI=data/lake            -> data/lake/<layer>/...
  - S3:     LAKE_URI=s3://               -> s3://<layer>/...   (one bucket per layer, as created by minio-init)
S3 credentials/endpoint come from S3_ENDPOINT, S3_ACCESS_KEY, S3_SECRET_KEY (defaults match docker-compose).
"""

from __future__ import annotations

import os
from pathlib import Path

import duckdb

LAYERS = ("raw", "bronze", "silver", "gold")
REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LAKE = str(REPO_ROOT / "data" / "lake")


class Lake:
    def __init__(self, uri: str | None = None):
        raw = uri or os.environ.get("LAKE_URI", DEFAULT_LAKE)
        self.uri = raw if raw == "s3://" else raw.rstrip("/")
        self.is_s3 = self.uri.startswith("s3://")

    def path(self, layer: str, *parts: str) -> str:
        assert layer in LAYERS, layer
        base = f"s3://{layer}" if self.is_s3 else f"{self.uri}/{layer}"
        return "/".join([base, *parts]) if parts else base

    def ensure_parent(self, path: str) -> None:
        if not self.is_s3:
            Path(path).parent.mkdir(parents=True, exist_ok=True)

    def connect(self, database: str = ":memory:", read_only: bool = False) -> duckdb.DuckDBPyConnection:
        con = duckdb.connect(database, read_only=read_only)
        if self.is_s3:
            endpoint = os.environ.get("S3_ENDPOINT", "localhost:9000")
            con.execute("INSTALL httpfs; LOAD httpfs;")
            con.execute(
                f"""CREATE OR REPLACE SECRET lake_s3 (
                    TYPE S3, KEY_ID '{os.environ.get("S3_ACCESS_KEY", "minioadmin")}',
                    SECRET '{os.environ.get("S3_SECRET_KEY", "minioadmin")}',
                    ENDPOINT '{endpoint}', URL_STYLE 'path', USE_SSL false)"""
            )
        return con

    def glob(self, con: duckdb.DuckDBPyConnection, pattern: str) -> list[str]:
        return sorted(r[0] for r in con.execute("SELECT file FROM glob(?)", [pattern]).fetchall())
