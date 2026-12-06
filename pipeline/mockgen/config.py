"""Configuration and hidden ground truth for the mock Switch data.

Product NAMES and RANGES come from https://drinkswitch.co.za/products/ (44 products, 8 ranges).
Provided by the project owner: shelf prices of roughly R11-R13, caffeine of 160 mg, and the list of
South African retailers. Everything else is MOCK: per-range prices within that band, flavour attributes
(judged from the names), limited-edition run dates, store counts, store types, ranging and all sales and
survey numbers.

Hidden structure (so the ML phase can be validated against known truth):

    survey utility      u_{ip} = beta_p + (W x_i) . a_p
    store product pull  share_{s,p} = softmax_p(alpha * Ubar_{type(s),p} + delta_p)

where x_i are respondent traits, a_p are product attributes, Ubar is the expected utility of a
store type's customer mix, and delta_p is the "survey vs sales gap": how much a product
over/under-performs what consumers say they want.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

ATTRS = ["sweetness", "sourness", "fruitiness", "candy_dessert", "tea_coffee", "botanical", "vitamin", "sugar_free"]
RESP_FEATS = ["young", "student", "sporty", "health_conscious", "adventurous"]

# range -> code, mock shelf price (ZAR, kept within the stated R11-R13 band), vitamin flag, sugar-free flag, size_ml, launch date
_RANGES = {
    "Main Line":          dict(code="MN", price=11.99, vit=0, sf=0, size=None, launch="2024-01-01"),
    "Limited Edition":    dict(code="LE", price=12.49, vit=0, sf=0, size=None, launch=None),  # per product below
    "Sugar Free":         dict(code="SF", price=12.49, vit=0, sf=1, size=None, launch="2024-01-01"),
    "Vita C":             dict(code="VC", price=12.49, vit=1, sf=0, size=None, launch="2024-01-01"),
    "Vita C Sugar Free":  dict(code="VS", price=12.79, vit=1, sf=1, size=None, launch="2025-06-01"),
    "Biogen G-Force":     dict(code="BG", price=12.79, vit=0, sf=0, size=None, launch="2024-01-01"),
    "Biogen Ultra-C":     dict(code="UC", price=12.79, vit=1, sf=1, size=None, launch="2025-03-01"),
    "300ml":              dict(code="TH", price=11.49, vit=0, sf=0, size=300, launch="2024-01-01"),
}

# (range, name, sweetness, sourness, fruitiness, candy_dessert, tea_coffee, botanical)
# Attribute scores are 0-1 judgements from the product names - assumptions, not facts.
_RAW = [
    ("Main Line", "Original", .6, .2, .1, 0, 0, 0),
    ("Main Line", "Element", .5, .3, .2, 0, 0, .5),
    ("Main Line", "Citrus Pine", .5, .7, .6, 0, 0, .8),
    ("Main Line", "Ginger Pine", .4, .3, .1, 0, 0, 1.0),
    ("Main Line", "Cranberry Cherry", .7, .4, .9, 0, 0, 0),
    ("Main Line", "Tropical", .8, .2, 1.0, 0, 0, 0),
    ("Main Line", "Dry Lemon", .3, .8, .6, 0, 0, 0),
    ("Main Line", "Kiwi Mango Strawberry", .8, .4, 1.0, 0, 0, 0),
    ("Main Line", "Watermelon Strawberry Pear", .9, .1, .9, 0, 0, 0),
    ("Main Line", "Coconut Passionfruit Tangerine", .8, .3, 1.0, 0, 0, 0),
    ("Limited Edition", "Orange Bubblegum", .9, .2, .5, 1.0, 0, 0),
    ("Limited Edition", "Mango Peach", .8, .2, 1.0, 0, 0, 0),
    ("Limited Edition", "Jelly Babies", .95, .2, .5, 1.0, 0, 0),
    ("Limited Edition", "Sour Teddies", .7, .95, .5, 1.0, 0, 0),
    ("Limited Edition", "Yuzu Rooibos Iced Tea", .4, .5, .4, 0, .9, .6),
    ("Limited Edition", "Peach Rooibos Iced Tea", .5, .2, .6, 0, .9, .5),
    ("Limited Edition", "Vanilla Cola Float", .9, .1, 0, 1.0, 0, 0),
    ("Limited Edition", "Strawberry Meringue", .9, .1, .7, 1.0, 0, 0),
    ("Limited Edition", "Lemon Meringue", .8, .5, .5, 1.0, 0, 0),
    ("Limited Edition", "Blueberry Meringue", .9, .1, .7, 1.0, 0, 0),
    ("Limited Edition", "Watermelon Strawberry", .9, .1, .9, 0, 0, 0),
    ("Limited Edition", "Medium Roast Coffee", .2, .1, 0, 0, 1.0, 0),
    ("Limited Edition", "Vanilla Coffee", .5, 0, 0, .5, 1.0, 0),
    ("Sugar Free", "Tropical Sugar Free", .3, .2, 1.0, 0, 0, 0),
    ("Sugar Free", "Mandarin Pear Cherry", .3, .3, .9, 0, 0, 0),
    ("Vita C", "Orange", .6, .4, .7, 0, 0, 0),
    ("Vita C", "Lemon Ginger", .4, .6, .4, 0, 0, .5),
    ("Vita C", "Grapefruit Naartjie", .5, .6, .8, 0, 0, 0),
    ("Vita C", "Blueberry Raspberry", .7, .4, .9, 0, 0, 0),
    ("Vita C", "Cranberry Cherry Mandarin", .7, .4, .9, 0, 0, 0),
    ("Vita C Sugar Free", "Goji Berry Starfruit", .3, .3, .9, 0, 0, .2),
    ("Vita C Sugar Free", "Guava Papaya", .3, .2, 1.0, 0, 0, 0),
    ("Vita C Sugar Free", "Cranberry Pomegranate", .3, .4, .9, 0, 0, 0),
    ("Biogen G-Force", "Blood Orange", .6, .5, .8, 0, 0, 0),
    ("Biogen G-Force", "Blueberry", .6, .3, .9, 0, 0, 0),
    ("Biogen G-Force", "Zero", .2, .2, .3, 0, 0, 0),
    ("Biogen Ultra-C", "Pineapple Orange", .3, .4, 1.0, 0, 0, 0),
    ("Biogen Ultra-C", "Citrus Raspberry", .3, .6, .9, 0, 0, 0),
    ("300ml", "Original, 300 ml", .6, .2, .1, 0, 0, 0),
    ("300ml", "Kiwi Hibiscus, 300 ml", .6, .4, .8, 0, 0, .6),
    ("300ml", "Creature Original, 300 ml", .7, .2, .1, 0, 0, 0),
    ("300ml", "Iron Brew Candyfloss, 300 ml", .9, .1, .2, 1.0, 0, 0),
    ("300ml", "Tutti Frutti Lime, 300 ml", .8, .6, .9, 0, 0, 0),
    ("300ml", "Vita C Orange, 300 ml", .6, .4, .7, 0, 0, 0),
]

# Mock limited-edition run windows (the site lists no dates): 150 days each, staggered, overlapping
_LE_LAUNCHES = [
    "2024-08-01", "2024-10-01", "2024-12-01", "2025-02-01", "2025-04-01", "2025-06-01", "2025-08-01",
    "2025-09-15", "2025-11-01", "2026-01-15", "2026-04-01", "2026-07-01", "2026-10-01",
]
LE_RUN_DAYS = 150
CAFFEINE_MG = 160  # stated by the project owner, same for every product


def _build_products() -> list[dict]:
    out, seen, le = [], {}, 0
    for i, (rng_, name, sw, so, fr, cd, tc, bo) in enumerate(_RAW):
        r = _RANGES[rng_]
        seen[rng_] = seen.get(rng_, 0) + 1
        launch, end = r["launch"], None
        if rng_ == "Limited Edition":
            launch = _LE_LAUNCHES[le]
            end = (pd.Timestamp(launch) + pd.Timedelta(days=LE_RUN_DAYS)).strftime("%Y-%m-%d")
            le += 1
        out.append(
            dict(
                product_id=f"P{i + 1:02d}",
                sku=f"SW-{r['code']}-{seen[rng_]:02d}",
                name=name,
                range=rng_,
                sweetness=sw, sourness=so, fruitiness=fr, candy_dessert=cd, tea_coffee=tc, botanical=bo,
                vitamin=r["vit"], sugar_free=r["sf"],
                caffeine_mg=CAFFEINE_MG,
                vitamin_c_mg=1000 if rng_ == "Biogen Ultra-C" else None,  # stated on the site
                size_ml=r["size"],
                list_price=r["price"],
                launch_date=launch,
                end_date=end,
            )
        )
    return out


PRODUCTS = _build_products()
N_PRODUCTS = len(PRODUCTS)  # 44
RANGE_OF = np.array([p["range"] for p in PRODUCTS])
NAME_TO_IDX = {p["name"]: i for i, p in enumerate(PRODUCTS)}

# --- hidden product effects (fixed seed, independent of Config.seed) -------------------------------
_BETA_RANGE = {"Main Line": 0.1, "Limited Edition": 0.3, "Sugar Free": -0.1, "Vita C": 0.0,
               "Vita C Sugar Free": -0.2, "Biogen G-Force": 0.0, "Biogen Ultra-C": -0.2, "300ml": -0.2}
_DELTA_RANGE = {"Main Line": 0.0, "Limited Edition": 0.4, "Sugar Free": -0.2, "Vita C": 0.2,
                "Vita C Sugar Free": -0.2, "Biogen G-Force": -0.1, "Biogen Ultra-C": -0.3, "300ml": -0.1}
_DELTA_OVERRIDE = {  # survey-vs-sales gap stories the ML should find
    "Original": 0.9, "Watermelon Strawberry Pear": 0.4, "Tropical Sugar Free": -0.3,
    "Medium Roast Coffee": -0.3, "Jelly Babies": 0.3, "Zero": -0.2,
}
_hrng = np.random.default_rng(2024)
BETA = np.array([_BETA_RANGE[p["range"]] for p in PRODUCTS]) + _hrng.normal(0, 0.2, N_PRODUCTS)
DELTA = (
    np.array([_DELTA_RANGE[p["range"]] + _DELTA_OVERRIDE.get(p["name"], 0.0) for p in PRODUCTS])
    + _hrng.normal(0, 0.15, N_PRODUCTS)
)
ALPHA = 1.2
PRICE_ELASTICITY = 1.4  # promo lift = (1 - DISCOUNT) ** -PRICE_ELASTICITY
PROMO_DISCOUNT = 0.20

# Taste matrix W: rows = ATTRS, cols = RESP_FEATS
W = np.array(
    [
        # young student sporty health adventurous
        [0.6, 0.3, -0.1, -0.9, 0.1],   # sweetness
        [0.5, 0.4, 0.0, -0.2, 0.4],    # sourness
        [0.3, 0.2, 0.2, 0.3, 0.1],     # fruitiness
        [0.5, 0.3, -0.3, -0.7, 0.6],   # candy_dessert
        [-0.2, 0.1, 0.1, 0.2, 0.3],    # tea_coffee
        [-0.3, -0.1, 0.2, 0.4, 0.7],   # botanical
        [-0.2, -0.1, 0.5, 0.9, 0.0],   # vitamin
        [-0.2, 0.0, 0.5, 1.2, -0.1],   # sugar_free
    ]
)

# Retailers named by the project owner. Store type, size, price multiplier and the source-file
# format are assumptions (fmt_key picks one of four file layouts in io.py).
CHAINS = {
    "Dis-Chem":           dict(store_type="pharmacy",    fmt="Pharmacy",      price_mult=1.01, prefix="DC",  size=0.8, fmt_key="D", slug="dis_chem"),
    "Sanga":              dict(store_type="convenience", fmt="Convenience",   price_mult=1.00, prefix="SG",  size=0.7, fmt_key="A", slug="sanga"),
    "Spar":               dict(store_type="supermarket", fmt="Supermarket",   price_mult=1.00, prefix="SP",  size=1.0, fmt_key="A", slug="spar"),
    "Pick n Pay":         dict(store_type="supermarket", fmt="Supermarket",   price_mult=0.98, prefix="PNP", size=1.2, fmt_key="C", slug="pick_n_pay"),
    "Superb Hyper":       dict(store_type="wholesale",   fmt="Hyper",         price_mult=0.97, prefix="SH",  size=1.3, fmt_key="B", slug="superb_hyper"),
    "Crazy Plastics":     dict(store_type="variety",     fmt="Variety",       price_mult=1.00, prefix="CP",  size=0.6, fmt_key="D", slug="crazy_plastics"),
    "Cosmetic Connection": dict(store_type="variety",    fmt="Variety",       price_mult=1.01, prefix="CC",  size=0.5, fmt_key="C", slug="cosmetic_connection"),
    "Makro":              dict(store_type="wholesale",   fmt="Wholesale",     price_mult=0.97, prefix="MK",  size=1.5, fmt_key="B", slug="makro"),
    "Captain Liquor":     dict(store_type="liquor",      fmt="Liquor store",  price_mult=1.01, prefix="CL",  size=0.8, fmt_key="A", slug="captain_liquor"),
}

# Expected respondent traits [young, student, sporty, health_conscious, adventurous] per store type
STORE_TYPE_MIX = {
    "pharmacy":    np.array([0.30, 0.15, 0.35, 0.50, 0.25]),
    "supermarket": np.array([0.35, 0.15, 0.30, 0.35, 0.30]),
    "wholesale":   np.array([0.35, 0.20, 0.30, 0.20, 0.30]),
    "liquor":      np.array([0.55, 0.25, 0.20, 0.10, 0.55]),
    "variety":     np.array([0.50, 0.30, 0.20, 0.20, 0.40]),
    "convenience": np.array([0.50, 0.30, 0.30, 0.20, 0.40]),
}

# Probability a store of a given type ranges (stocks) a product from each range
_T = ["pharmacy", "supermarket", "wholesale", "liquor", "variety", "convenience"]
RANGING = {
    r: dict(zip(_T, v))
    for r, v in {
        "Main Line":         [0.98, 0.98, 0.98, 0.98, 0.98, 0.98],
        "Limited Edition":   [0.50, 0.75, 0.60, 0.70, 0.50, 0.80],
        "Sugar Free":        [0.80, 0.90, 0.70, 0.40, 0.50, 0.80],
        "Vita C":            [0.95, 0.80, 0.60, 0.10, 0.30, 0.60],
        "Vita C Sugar Free": [0.90, 0.70, 0.50, 0.05, 0.20, 0.50],
        "Biogen G-Force":    [0.80, 0.50, 0.50, 0.30, 0.30, 0.60],
        "Biogen Ultra-C":    [0.80, 0.50, 0.40, 0.10, 0.20, 0.40],
        "300ml":             [0.20, 0.30, 0.60, 0.60, 0.40, 0.50],
    }.items()
}

REGIONS = {
    "Western Cape": [("Cape Town", -33.92, 18.42), ("Stellenbosch", -33.93, 18.86)],
    "Gauteng": [("Johannesburg", -26.20, 28.05), ("Pretoria", -25.75, 28.19)],
    "KwaZulu-Natal": [("Durban", -29.86, 31.02), ("Pietermaritzburg", -29.60, 30.38)],
    "Eastern Cape": [("Gqeberha", -33.96, 25.60), ("East London", -33.02, 27.91)],
}
REGION_WEIGHTS = {"Western Cape": 0.3, "Gauteng": 0.35, "KwaZulu-Natal": 0.2, "Eastern Cape": 0.15}


def attribute_matrix() -> np.ndarray:
    """A: (n_products, n_attrs)."""
    return np.array([[p[a] for a in ATTRS] for p in PRODUCTS], dtype=float)


def utility(x: np.ndarray) -> np.ndarray:
    """Latent utility u_{ip} = beta_p + (W x_i) . a_p.  x: (n, 5) or (5,) -> (n, P) or (P,)."""
    x = np.asarray(x, dtype=float)
    return BETA + (x @ W.T) @ attribute_matrix().T


@dataclass
class Config:
    seed: int = 42
    start: str = "2024-07-01"
    end: str = "2026-11-30"
    stores_per_chain: int = 7
    n_respondents: int = 3000
    base_total: float = 80.0  # mean daily units across all products for an average store
    # data-quality issue rates (all injected deliberately)
    dup_rate: float = 0.003
    late_rate: float = 0.01
    null_store_rate: float = 0.0005
    return_rate: float = 0.001
    outlier_rate: float = 0.0002
    extra: dict = field(default_factory=dict)
