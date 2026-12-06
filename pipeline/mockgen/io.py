"""Write mock data as messy 'source system' files, with deliberate data-quality issues."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import config as C


def _pick(rng, n, rate):
    return np.nonzero(rng.random(n) < rate)[0]


def write_sales(sales: pd.DataFrame, out: Path, cfg: C.Config, rng: np.random.Generator) -> dict:
    """One CSV per chain per month, each chain with its own column names and quirks."""
    counts = dict(late=0, dup=0, null_store=0, returns=0, outliers=0, schema_drift_files=0)
    for chain, df in sales.drop(columns=["promo"]).groupby("chain"):
        df = df.reset_index(drop=True).copy()
        df["units"] = df["units"].astype(int)
        df["file_month"] = df["date"].dt.to_period("M")
        last = df["file_month"].max()

        # late-arriving rows land in the next month's file
        li = _pick(rng, len(df), cfg.late_rate)
        li = li[df["file_month"].iloc[li].values != last]
        df.loc[li, "file_month"] = df.loc[li, "file_month"] + 1
        counts["late"] += len(li)

        ni = _pick(rng, len(df), cfg.null_store_rate)
        df.loc[ni, "chain_store_id"] = ""
        counts["null_store"] += len(ni)

        ri = _pick(rng, len(df), cfg.return_rate)
        df.loc[ri, "units"] = -rng.integers(1, 3, len(ri))
        counts["returns"] += len(ri)

        oi = _pick(rng, len(df), cfg.outlier_rate)
        df.loc[oi, "units"] = df.loc[oi, "units"].abs() * 50
        counts["outliers"] += len(oi)

        di = _pick(rng, len(df), cfg.dup_rate)
        df = pd.concat([df, df.iloc[di]], ignore_index=True)
        counts["dup"] += len(di)

        folder = out / "sales" / C.CHAINS[chain]["slug"]
        folder.mkdir(parents=True, exist_ok=True)
        for month, part in df.groupby("file_month"):
            part = part.sort_values(["date", "chain_store_id"])
            ym = str(month)
            fk = C.CHAINS[chain]["fmt_key"]
            if fk == "A":
                name = "qty_sold" if ym >= "2026-03" else "units"  # schema drift
                counts["schema_drift_files"] += int(ym >= "2026-03")
                o = pd.DataFrame(
                    {
                        "transaction_date": part["date"].dt.strftime("%Y-%m-%d"),
                        "store_id": part["chain_store_id"],
                        "sku": part["sku"],
                        name: part["units"],
                        "unit_price": part["unit_price"],
                    }
                )
            elif fk == "B":
                o = pd.DataFrame(
                    {
                        "date": part["date"].dt.strftime("%d/%m/%Y"),
                        "site_code": part["chain_store_id"],
                        "product_code": part["sku"],
                        "qty": part["units"],
                        "price": part["unit_price"],
                    }
                )
            elif fk == "C":
                price = part["unit_price"].map(lambda v: f"R{v:.2f}".replace(".", ","))
                price[rng.random(len(price)) < 0.01] = ""
                o = pd.DataFrame(
                    {
                        "sale_date": part["date"].dt.strftime("%Y-%m-%d"),
                        "store_no": part["chain_store_id"],
                        "sku": part["sku"],
                        "units": part["units"],
                        "unit_price": price,
                    }
                )
            else:  # D: extra till_id column
                o = pd.DataFrame(
                    {
                        "transaction_date": part["date"].dt.strftime("%Y-%m-%d"),
                        "outlet_id": part["chain_store_id"],
                        "sku": part["sku"],
                        "units": part["units"],
                        "unit_price": part["unit_price"],
                        "till_id": rng.integers(1, 5, len(part)),
                    }
                )
            o.to_csv(folder / f"sales_{ym}.csv", index=False)
    return counts


def write_dims(stores: pd.DataFrame, weather: pd.DataFrame, promos: pd.DataFrame, out: Path) -> None:
    ref = out / "reference"
    ref.mkdir(parents=True, exist_ok=True)
    stores.drop(columns=["scale", "store_type"]).to_csv(ref / "stores.csv", index=False)
    pd.DataFrame(C.PRODUCTS).rename(columns={"name": "product_name"}).to_csv(ref / "products.csv", index=False)
    weather.assign(date=weather["date"].dt.strftime("%Y-%m-%d")).to_csv(ref / "weather.csv", index=False)
    promos.assign(
        promo_start=promos["promo_start"].dt.strftime("%Y-%m-%d"), promo_end=promos["promo_end"].dt.strftime("%Y-%m-%d")
    ).to_csv(ref / "promotions.csv", index=False)


def _noisy_name(rng, name: str) -> str:
    r = rng.random()
    if r < 0.03:
        return name.lower()
    if r < 0.05:
        return name.upper()
    if r < 0.07:
        return f" {name} "
    if r < 0.08:
        return name.replace(" ", "  ")
    return name


def write_survey(respondents, ratings, choices, out: Path, rng: np.random.Generator) -> dict:
    folder = out / "survey"
    folder.mkdir(parents=True, exist_ok=True)
    name_of = {p["product_id"]: p["name"] for p in C.PRODUCTS}
    counts = {}

    r = respondents.copy()
    r["age"] = r["age"].astype(object)
    bad = rng.random(len(r))
    r.loc[bad < 0.02, "age"] = "N/A"
    r.loc[(bad >= 0.02) & (bad < 0.04), "age"] = r["age"].astype(str) + " yrs"
    yes, no = ["1", "Y", "yes", "TRUE"], ["0", "N", "no", "FALSE"]
    r["student"] = [rng.choice(yes if v == 1 else no) for v in r["student"]]
    r.loc[rng.random(len(r)) < 0.03, "student"] = ""
    r.loc[rng.random(len(r)) < 0.05, "region"] = None
    di = _pick(rng, len(r), 0.01)
    r = pd.concat([r, r.iloc[di]], ignore_index=True)
    counts["dup_respondents"] = len(di)
    r.to_csv(folder / "respondents.csv", index=False)

    rt = ratings.copy()
    rt["flavour"] = [_noisy_name(rng, name_of[f]) for f in rt["product_id"]]
    oi = _pick(rng, len(rt), 0.003)
    rt.loc[oi, "rating"] = rng.choice([0, 6], len(oi))
    counts["out_of_range_ratings"] = len(oi)
    rt.drop(columns=["product_id"]).to_csv(folder / "ratings.csv", index=False)

    ch = choices.copy()
    for col in ["option_1", "option_2", "option_3", "chosen"]:
        ch[col] = [_noisy_name(rng, name_of[f]) for f in ch[col]]
    ch.to_csv(folder / "choices.csv", index=False)
    return counts


def write_truth(stores: pd.DataFrame, injected: dict, cfg: C.Config, path: Path) -> None:
    """Ground truth for validating ML later. Lives OUTSIDE the lake so ingestion never sees it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    truth = dict(
        seed=cfg.seed,
        products=[p["product_id"] for p in C.PRODUCTS],
        product_names=[p["name"] for p in C.PRODUCTS],
        product_ranges=[p["range"] for p in C.PRODUCTS],
        attrs=C.ATTRS,
        resp_feats=C.RESP_FEATS,
        beta=C.BETA.tolist(),
        delta=C.DELTA.tolist(),
        alpha=C.ALPHA,
        price_elasticity=C.PRICE_ELASTICITY,
        promo_discount=C.PROMO_DISCOUNT,
        promo_lift=(1 - C.PROMO_DISCOUNT) ** (-C.PRICE_ELASTICITY),
        W=C.W.tolist(),
        store_type_mix={k: v.tolist() for k, v in C.STORE_TYPE_MIX.items()},
        store_scale=dict(zip(stores["chain"] + "|" + stores["chain_store_id"], stores["scale"].round(4))),
        injected_issues=injected,
    )
    path.write_text(json.dumps(truth, indent=2, default=float))
