"""CLI: python -m pipeline.mockgen --seed 42 --out data/lake/raw"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np

from . import config as C
from . import io, sales, survey


def generate(cfg: C.Config, out: Path, truth_path: Path) -> dict:
    rng = np.random.default_rng(cfg.seed)
    stores = sales.build_stores(cfg, rng)
    sales_df, weather, promos = sales.simulate_sales(cfg, rng, stores)
    resp, ratings, choices = survey.simulate_survey(cfg, rng)

    if out.exists():
        shutil.rmtree(out)
    io.write_dims(stores, weather, promos, out)
    sales_issues = io.write_sales(sales_df, out, cfg, rng)
    survey_issues = io.write_survey(resp, ratings, choices, out, rng)
    injected = {**sales_issues, **survey_issues}
    io.write_truth(stores, injected, cfg, truth_path)

    manifest = dict(
        note="MOCK DATA - invented flavours, chains and prices.",
        seed=cfg.seed,
        period=[cfg.start, cfg.end],
        stores=len(stores),
        sales_rows_clean=len(sales_df),
        respondents=cfg.n_respondents,
        files=sorted(str(p.relative_to(out)) for p in out.rglob("*.csv")),
    )
    (out / "_manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate mock Switch sales + survey data")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=Path, default=Path("data/lake/raw"))
    ap.add_argument("--truth", type=Path, default=Path("data/_truth/ground_truth.json"))
    ap.add_argument("--start", default="2024-07-01")
    ap.add_argument("--end", default="2026-11-30")
    ap.add_argument("--stores-per-chain", type=int, default=7)
    ap.add_argument("--respondents", type=int, default=3000)
    a = ap.parse_args()
    cfg = C.Config(
        seed=a.seed, start=a.start, end=a.end, stores_per_chain=a.stores_per_chain, n_respondents=a.respondents
    )
    m = generate(cfg, a.out, a.truth)
    print(f"Wrote {len(m['files'])} files to {a.out} ({m['sales_rows_clean']:,} clean sales rows, {m['stores']} stores)")


if __name__ == "__main__":
    main()
