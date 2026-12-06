"""Mock store-level daily sales and weather."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C


def build_stores(cfg: C.Config, rng: np.random.Generator) -> pd.DataFrame:
    regions = list(C.REGION_WEIGHTS)
    rows = []
    for chain, meta in C.CHAINS.items():
        for k in range(1, cfg.stores_per_chain + 1):
            region = rng.choice(regions, p=list(C.REGION_WEIGHTS.values()))
            city, lat, lon = C.REGIONS[region][rng.integers(len(C.REGIONS[region]))]
            late_open = rng.random() < 0.10
            open_date = (
                pd.Timestamp(cfg.start) + pd.Timedelta(days=int(rng.integers(30, 500)))
                if late_open
                else pd.Timestamp("2023-06-01")
            )
            rows.append(
                dict(
                    chain=chain,
                    chain_store_id=f"{meta['prefix']}{k:03d}",
                    store_name=f"{chain} {city} {k}",
                    format=meta["fmt"],
                    region=region,
                    city=city,
                    latitude=round(lat + rng.normal(0, 0.05), 5),
                    longitude=round(lon + rng.normal(0, 0.05), 5),
                    open_date=open_date.strftime("%Y-%m-%d"),
                    store_type=meta["store_type"],
                    scale=float(meta["size"] * np.exp(rng.normal(0, 0.3))),
                )
            )
    return pd.DataFrame(rows)


_DOW = {  # Mon..Sun
    "pharmacy": [1.00, 1.00, 1.00, 1.00, 1.05, 1.10, 0.85],
    "supermarket": [0.90, 0.90, 0.90, 0.95, 1.10, 1.30, 1.10],
    "wholesale": [0.85, 0.85, 0.90, 1.00, 1.20, 1.25, 0.85],
    "liquor": [0.70, 0.70, 0.80, 1.00, 1.50, 1.50, 0.90],
    "variety": [0.90, 0.90, 0.90, 0.95, 1.10, 1.30, 1.00],
    "convenience": [0.95, 0.95, 0.95, 1.00, 1.15, 1.15, 0.90],
}


def simulate_sales(cfg: C.Config, rng: np.random.Generator, stores: pd.DataFrame):
    """Return (sales, weather, promos). `sales` includes a truth-only `promo` column."""
    days = pd.date_range(cfg.start, cfg.end, freq="D")
    T, S, F = len(days), len(stores), C.N_PRODUCTS
    dow, doy, dom, month = days.dayofweek.values, days.dayofyear.values, days.day.values, days.month.values
    types = stores["store_type"].values
    student = np.array([C.STORE_TYPE_MIX[x][1] for x in types])  # student share of customers

    # weather: seasonal + AR(1), per region
    regions = list(C.REGION_WEIGHTS)
    temp = np.zeros((len(regions), T))
    for r in range(len(regions)):
        e = np.zeros(T)
        for t in range(1, T):
            e[t] = 0.7 * e[t - 1] + rng.normal(0, 2.0)
        temp[r] = 22 + rng.normal(0, 1.0) + 6 * np.cos(2 * np.pi * (doy - 15) / 365) + e
    reg_idx = np.array([regions.index(r) for r in stores["region"]])
    heat = np.exp(0.025 * (temp[reg_idx] - 22))  # (S, T)

    typedow = np.array([_DOW[t] for t in types])[:, dow]  # (S, T)
    annual = 1 + 0.25 * np.cos(2 * np.pi * (doy - 15) / 365)
    payday = 1 + 0.10 * (dom >= 25)
    exam = np.isin(month, [5, 6, 10, 11])  # exam seasons lift student-heavy stores
    holiday = ((month == 12) & (dom >= 15)) | (month == 1)  # student holiday dip
    calendar = 1 + student[:, None] * (0.45 * exam[None, :] - 0.6 * holiday[None, :])
    opened = days.values[None, :] >= pd.to_datetime(stores["open_date"]).values[:, None]

    base = cfg.base_total * stores["scale"].values[:, None] * typedow * annual * payday * calendar * heat * opened

    # flavour share per store type: softmax(alpha * Ubar + delta)
    Ubar = np.array([C.utility(C.STORE_TYPE_MIX[t]) for t in types])  # (S, F)
    z = C.ALPHA * Ubar + C.DELTA
    share = np.exp(z - z.max(axis=1, keepdims=True))
    share /= share.sum(axis=1, keepdims=True)

    # promos: random 14-day windows, ~1 per 120 days per store-flavour
    start = rng.random((S, F, T)) < 1 / 120
    c = np.cumsum(start, axis=2)
    lagged = np.concatenate([np.zeros((S, F, 14), dtype=c.dtype), c[:, :, :-14]], axis=2)
    promo = (c - lagged) > 0
    promo_mult = np.where(promo, (1 - C.PROMO_DISCOUNT) ** (-C.PRICE_ELASTICITY), 1.0)

    # product lifecycle: launch ramp (limited editions get a novelty spike) and a hard end date.
    # Store rollout lags launch by 0-30 days.
    life = np.ones((S, F, T))
    for j, p in enumerate(C.PRODUCTS):
        ld = pd.Timestamp(p["launch_date"])
        ed = pd.Timestamp(p["end_date"]) if p["end_date"] else None
        if ld <= pd.Timestamp(cfg.start) and ed is None:
            continue
        offs = rng.integers(0, 31, S)
        off_td = pd.to_timedelta(offs, unit="D")
        d = (days.values[None, :] - (ld + off_td).values[:, None]) / np.timedelta64(1, "D")
        dd = np.clip(d, 0, None)
        if p["range"] == "Limited Edition":
            curve = (1 - np.exp(-dd / 10)) * (1 + 0.8 * np.exp(-dd / 30))
        else:
            curve = (1 - np.exp(-dd / 45)) * (1 + 0.6 * np.exp(-dd / 20))
        curve = np.where(d >= 0, curve, 0.0)
        if ed is not None:
            curve = np.where(days.values[None, :] < (ed + off_td).values[:, None], curve, 0.0)
        life[:, j, :] = curve

    # ranging: each store stocks a random subset of products, by range and store type
    stock_p = np.array([[C.RANGING[p["range"]][t] for p in C.PRODUCTS] for t in types])  # (S, F)
    stocked = rng.random((S, F)) < stock_p

    mu = base[:, None, :] * share[:, :, None] * promo_mult * life * stocked[:, :, None]
    k = 8.0  # overdispersion
    units = rng.poisson(mu * rng.gamma(k, 1 / k, mu.shape))

    si, fi, ti = np.nonzero(units > 0)
    chain = stores["chain"].values[si]
    mult = np.array([C.CHAINS[c]["price_mult"] for c in chain])
    list_price = np.array([p["list_price"] for p in C.PRODUCTS])[fi]
    p = promo[si, fi, ti]
    price = np.round(list_price * mult * (1 - C.PROMO_DISCOUNT * p), 2)

    # promo calendar as retailers would supply it (only for open stores that range the product)
    ps, pf, pt = np.nonzero(start & stocked[:, :, None] & opened[:, None, :])
    promos = pd.DataFrame(
        {
            "chain": stores["chain"].values[ps],
            "chain_store_id": stores["chain_store_id"].values[ps],
            "sku": np.array([p["sku"] for p in C.PRODUCTS])[pf],
            "promo_start": days[pt],
            "promo_end": days[pt] + pd.Timedelta(days=13),
            "discount_pct": int(C.PROMO_DISCOUNT * 100),
        }
    )

    sales = pd.DataFrame(
        {
            "date": days[ti],
            "chain": chain,
            "chain_store_id": stores["chain_store_id"].values[si],
            "sku": np.array([p["sku"] for p in C.PRODUCTS])[fi],
            "units": units[si, fi, ti],
            "unit_price": price,
            "promo": p,
        }
    )
    weather = pd.DataFrame(
        [
            dict(date=d, region=regions[r], temp_max_c=round(float(temp[r, t]) + 6, 1))
            for r in range(len(regions))
            for t, d in enumerate(days)
        ]
    )
    return sales, weather, promos
