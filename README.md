# Switch Analytics

Sales and flavour-performance analytics for an energy drink brand. Ingest → transform → serve → ML → dashboard.
**All data is mock.** Product names and ranges are the 44 products listed at https://drinkswitch.co.za/products/ (8 ranges). Shelf prices (R11–R13), caffeine (160 mg) and the retailer list were supplied by the project owner; flavour attributes, limited-edition run dates, store types, ranging, SKUs and every sales and survey number are invented.

## Architecture

```
mock generators ─► raw files ─► Bronze ─► Silver ─► Gold ─► Postgres ─► FastAPI ─► React
 (sales, survey)   (MinIO/S3)   (as-is)   (clean)  (marts)   (serving)    (API)    (dashboard)
                                                      └─► ML (features → training → MLflow → predictions)
```

Stack: MinIO + Parquet, Dagster, dbt + DuckDB, Postgres, FastAPI, React/TypeScript, scikit-learn / LightGBM / PyTorch, MLflow.

## Phases

| # | Phase | Status |
|---|-------|--------|
| 1 | Foundation: repo, Compose (MinIO, Postgres), mock data generators | **done** |
| 2 | Pipeline: Bronze → Silver → Gold with dbt tests, load Postgres | next |
| 3 | Serving: FastAPI + first React pages | |
| 4 | ML: forecasting, flavour drivers, preference models | |
| 5 | Polish: CI, data-quality alerts, write-up, optional GCP | |

## Quick start

```bash
make setup     # uv sync
make data      # ~2 s: writes data/raw (+ data/_truth/ground_truth.json)
make test
make up        # MinIO (:9001 console) + Postgres (:5432)
make init      # create buckets, mirror data/raw into the raw bucket
```

## The mock data

`data/raw` mimics what source systems would drop off:

| Path | What | Deliberate mess |
|------|------|-----------------|
| `sales/<chain>/sales_YYYY-MM.csv` | Daily units and price per store and SKU, 9 South African retailers (Dis-Chem, Sanga, Spar, Pick n Pay, Superb Hyper, Crazy Plastics, Cosmetic Connection, Makro, Captain Liquor), 63 stores, Jul 2024 – Nov 2026 | Different column names per chain; Spar, Sanga and Captain Liquor rename `units` → `qty_sold` from 2026-03; Makro and Superb Hyper use `DD/MM/YYYY` and different column names; Pick n Pay and Cosmetic Connection prices like `"R12,49"` with blanks; Dis-Chem and Crazy Plastics add a `till_id` column; duplicates, late-arriving rows, null store ids, returns (negative units), outliers |
| `reference/stores.csv`, `products.csv`, `weather.csv` | Store master, product master (44 products: range, attributes, mock price, launch/end date), daily max temperature by region | Chain-specific store ids |
| `survey/respondents.csv`, `ratings.csv`, `choices.csv` | Forum/poll style respondents, 1–5 flavour ratings (~25% of products observed per respondent), 6 choice tasks of 3 products each | Age as `N/A` or `22 yrs`, mixed Y/yes/TRUE booleans, duplicate respondents, flavour names with case and whitespace noise, out-of-range ratings |

### Hidden truth (for validating ML in phase 4)

`data/_truth/ground_truth.json` lives **outside** `data/raw` so ingestion never sees it. Two linked structures drive the data:

- Survey utility: $u_{if}=\beta_f+(W\,\mathbf{x}_i)^\top\mathbf{a}_f$, with choices drawn from a multinomial logit.
- Store sales share: $\text{share}_{s,f}=\operatorname{softmax}_f\!\big(\alpha\,\bar U_{\text{type}(s),f}+\delta_f\big)$, where $\delta_f$ is the *survey-vs-sales gap* (e.g. Original and Watermelon Strawberry Pear over-perform, Tropical Sugar Free and Medium Roast Coffee under-perform).
- Promo lift $=(1-d)^{-\varepsilon}$ with $d=0.2$, $\varepsilon=1.4$ (≈ 1.37×; promo prices dip below R11), plus weekday patterns by store type, month-end payday, summer, heat, and exam-season/holiday swings that scale with each store type's student share.
- Product lifecycle: 13 limited editions with staggered, overlapping 150-day runs (novelty spike, then a hard stop); Vita C Sugar Free (Jun 2025) and Biogen Ultra-C (Mar 2025) ramp up as new ranges.
- Store ranging: each store stocks a random subset of products, with probability by range and store type (e.g. Vita C mostly in pharmacies and supermarkets, 300 ml more in wholesale and liquor stores, Vita C ranges rarely in liquor stores). Store types are assumptions: pharmacy, supermarket, wholesale, liquor, variety, convenience.

`tests/test_mockgen.py` checks determinism, injected issues, the 44-product catalogue, limited-edition time boxing, the promo lift, and that product shares and survey choices recover the hidden structure.

## Layout

```
infra/       docker-compose.yml
pipeline/    mockgen/ (phase 1); Dagster + dbt project arrive in phase 2
ml/  api/  dashboard/   placeholders for phases 3-4
tests/       data/ (git-ignored)
```
