"""Checks that the mock data is deterministic, messy on purpose, and that the hidden truth is recoverable."""

import json

import numpy as np
import pandas as pd
import pytest

from pipeline.mockgen import config as C
from pipeline.mockgen import sales as S
from pipeline.mockgen import survey as V
from pipeline.mockgen.__main__ import generate


@pytest.fixture(scope="module")
def small():
    cfg = C.Config(seed=7, start="2024-07-01", end="2025-06-30", stores_per_chain=8, n_respondents=2000)
    rng = np.random.default_rng(cfg.seed)
    stores = S.build_stores(cfg, rng)
    sales, weather, promos = S.simulate_sales(cfg, rng, stores)
    resp, ratings, choices = V.simulate_survey(cfg, rng)
    return cfg, stores, sales, resp, ratings, choices


def test_deterministic(tmp_path):
    cfg = C.Config(seed=1, start="2025-01-01", end="2025-02-15", stores_per_chain=2, n_respondents=50)
    a = generate(cfg, tmp_path / "a", tmp_path / "ta.json")
    b = generate(cfg, tmp_path / "b", tmp_path / "tb.json")
    assert a["sales_rows_clean"] == b["sales_rows_clean"]
    f = a["files"][-1]
    assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes()


def test_issues_injected_and_truth_separate(tmp_path):
    cfg = C.Config(seed=3, start="2025-01-01", end="2025-04-30", stores_per_chain=5, n_respondents=300)
    generate(cfg, tmp_path / "raw", tmp_path / "_truth" / "gt.json")
    gt = json.loads((tmp_path / "_truth" / "gt.json").read_text())
    assert gt["injected_issues"]["dup"] > 0 and gt["injected_issues"]["late"] > 0
    assert not list((tmp_path / "raw").rglob("*truth*"))
    fm = pd.read_csv(next((tmp_path / "raw" / "sales" / "pick_n_pay").glob("*.csv")), dtype=str)
    assert fm["unit_price"].dropna().str.startswith("R").all()


def test_promo_lift_matches_truth(small):
    _, _, sales, *_ = small
    lift = sales[sales.promo].units.mean() / sales[~sales.promo].units.mean()
    assert lift == pytest.approx((1 - C.PROMO_DISCOUNT) ** -C.PRICE_ELASTICITY, rel=0.12)


def test_product_share_matches_hidden_softmax(small):
    """Among always-on products, sales share by store type ~ softmax(alpha*Ubar+delta) x ranging prob."""
    _, stores, sales, *_ = small
    est_all = [i for i, p in enumerate(C.PRODUCTS) if p["launch_date"] <= "2024-07-01" and p["end_date"] is None]
    for t in C.STORE_TYPE_MIX:
        # skip rarely-ranged products: with few stores per type their realised stocking is too random
        est = [i for i in est_all if C.RANGING[C.PRODUCTS[i]["range"]][t] >= 0.5]
        skus = [C.PRODUCTS[i]["sku"] for i in est]
        ids = stores.loc[stores.store_type == t, "chain_store_id"]
        obs = sales[sales.chain_store_id.isin(ids) & sales.sku.isin(skus) & ~sales.promo].groupby("sku").units.sum()
        obs = obs.reindex(skus).fillna(1)
        z = C.ALPHA * C.utility(C.STORE_TYPE_MIX[t]) + C.DELTA
        stock = np.array([C.RANGING[C.PRODUCTS[i]["range"]][t] for i in est])
        exp = np.exp(z[est]) * stock
        assert np.corrcoef(np.log(obs / obs.sum()), np.log(exp / exp.sum()))[0, 1] > 0.9


def test_limited_editions_are_time_boxed(small):
    _, _, sales, *_ = small
    le = [p for p in C.PRODUCTS if p["range"] == "Limited Edition" and p["end_date"] < "2025-06-30"]
    assert le
    for p in le:
        d = sales[sales.sku == p["sku"]]["date"]
        assert d.min() >= pd.Timestamp(p["launch_date"])
        assert d.max() < pd.Timestamp(p["end_date"]) + pd.Timedelta(days=31)


def test_survey_choices_reflect_utility(small):
    *_, resp, ratings, choices = small
    shown = pd.concat([choices[c] for c in ["option_1", "option_2", "option_3"]]).value_counts()
    won = choices["chosen"].value_counts()
    rate = (won / shown).reindex([p["product_id"] for p in C.PRODUCTS])
    X = resp[["age", "student", "sporty", "health_conscious", "adventurous"]].copy()
    X["age"] = (X["age"] < 25).astype(float)
    true_u = C.utility(X.values.astype(float)).mean(axis=0)
    assert np.corrcoef(rate.values, true_u)[0, 1] > 0.9


def test_catalogue_matches_site():
    assert C.N_PRODUCTS == 44
    assert len({p["name"] for p in C.PRODUCTS}) == 44 and len({p["sku"] for p in C.PRODUCTS}) == 44
    assert sum(p["range"] == "Limited Edition" for p in C.PRODUCTS) == 13


def test_prices_caffeine_and_retailers(small):
    _, stores, sales, *_ = small
    shelf = sales[~sales.promo].unit_price
    assert shelf.between(11.0, 13.0).all(), (shelf.min(), shelf.max())
    assert all(p["caffeine_mg"] == 160 for p in C.PRODUCTS)
    assert set(stores.chain) == {
        "Dis-Chem", "Sanga", "Spar", "Pick n Pay", "Superb Hyper", "Crazy Plastics",
        "Cosmetic Connection", "Makro", "Captain Liquor",
    }
