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
| 2 | Pipeline: Bronze → Silver → Gold with dbt tests, load Postgres | **done** (this branch) |
| 3 | Serving: FastAPI + first React pages | |
| 4 | ML: forecasting, flavour drivers, preference models | |
| 5 | Polish: CI, data-quality alerts, write-up, optional GCP | |

## Quick start

```bash
make setup          # uv sync
make data           # ~4 s: mock source files -> data/lake/raw (+ hidden truth in data/_truth)
make up             # Postgres (:5432) + MinIO (:9001 console)
make pipeline       # raw -> Bronze -> Silver -> Gold -> Parquet -> Postgres (~30 s)
make dev            # Dagster UI on :3000 to browse/run the asset graph
make test
```

No Docker? `make pipeline-no-pg` runs everything except the Postgres load, and the result is in `data/warehouse.duckdb`.

## The pipeline

```
data/lake/raw/*.csv ──► bronze/*.parquet ──► DuckDB (dbt) ──► silver.* ──► gold.* ──► gold/*.parquet
 (source drops)        (as received +        views over        clean,       star schema   + Postgres `gold` schema
                        lineage columns)     Bronze            typed,       + marts       (what the API reads)
                                                               rejects
```

Dagster owns the orchestration: `bronze_sales` is **monthly-partitioned** (one file-month at a time), then the dbt project runs as assets (seeds, models and tests, with lineage per model), then `gold_parquet` and `postgres_gold`.

| Layer | What happens | Key tables |
|-------|--------------|-----------|
| **Bronze** | Raw CSV → Parquet, every column kept as text, nothing renamed or fixed. Adds `_source_file`, `_row_number`, `_ingested_at` (and `_chain_slug`, `_file_month` for sales). Idempotent per month. | `bronze/sales/chain_slug=*/file_month=*/`, `bronze/reference/*`, `bronze/survey/*` |
| **Silver** | One schema for the 4 chain file layouts (`stg_sales_standardised`, driven by `seeds/chain_map.csv`), typing, validation, de-duplication, flags. Every row either lands in a clean table or in a rejects table with a reason, and a dbt test enforces `bronze = silver + rejects`. | `slv_sales`, `slv_sales_rejects`, `slv_stores`, `slv_products`, `slv_respondents`, `slv_ratings`, `slv_choices`, `slv_survey_rejects` |
| **Gold** | Star schema, a dense daily sales fact, and the marts the dashboard reads. | `dim_*`, `fct_sales_daily`, `fct_survey_*`, `mart_product_leaderboard`, `mart_store_performance`, `mart_sales_monthly`, `mart_promo_effect`, `mart_survey_vs_sales_gap` |

### Silver cleaning rules

| Issue | Rule |
|-------|------|
| Different column names per chain, `units` → `qty_sold` drift | Per-layout mapping in one model; `brz_sales` guarantees the drifted column exists |
| `DD/MM/YYYY` vs ISO dates | `parse_date` macro, format per chain from the seed |
| Prices like `"R12,49"`, blanks | Strip `R`, comma → point; blank → `NULL` with `price_missing` flag |
| Duplicates | One row kept per store × product × day (latest file wins); the rest go to rejects as `duplicate` |
| Late-arriving rows | Date comes from the row, not the file; flagged `is_late_arrival` |
| Missing store id / unknown store / unknown SKU / bad date or units | Rejected with a reason |
| Returns (negative units) | Kept, flagged `is_return`, excluded from demand |
| Outliers | Kept, flagged `is_outlier` when units exceed `max(25, 10 × the store-product median)`; unknown (`NULL`) in Gold, not zero |
| Survey: `N/A` / `22 yrs` ages, `Y`/`yes`/`TRUE`, name noise, duplicate respondents, out-of-range ratings | Parsed, normalised, name-matched to `product_id`, de-duplicated; unmatched or invalid rows rejected |

### Gold design choices

- **Dense fact.** `fct_sales_daily` has a row for every store × product × day between that pair's first and last observed sale; days with no row become `units = 0`. Stocking is not in any source, so "ranged" is *inferred* this way (a modelling assumption).
- **Promo calendar.** Retailers supply promo windows (`reference/promotions.csv`), so `is_promo` is known even on zero-sale days, and the promo-lift mart is not biased toward days that sold.
- **Survey-vs-sales gap.** With $\text{pick rate}_p=\text{chosen}_p/\text{shown}_p$ and demand rate = units per ranged, non-promo store-day:
$$\text{gap}_p = 100\left(\frac{d_p}{\sum_q d_q}-\frac{r_p}{\sum_q r_q}\right)\ \text{pp},$$
  where $d_p$ is the demand rate and $r_p$ the pick rate. Positive means a product sells better than consumers say they want it.

### Checked against the hidden truth

On the full mock dataset the pipeline reproduces what the generator injected: 2,303/2,303 duplicates, 413/413 missing store ids, 857/857 returns, 94/94 bad ratings, 153 flagged vs 152 injected outliers; overall promo lift 1.35 vs true 1.37; correlation 0.86 between the log survey-vs-sales gap and the true hidden flavour effect. `tests/test_pipeline.py` asserts these on a smaller dataset.

### S3 / MinIO mode (written, not yet exercised)

The same code reads and writes buckets when pointed at them:

```bash
make up && make init
export LAKE_URI=s3:// DBT_TARGET=s3 S3_ENDPOINT=localhost:9000 S3_ACCESS_KEY=minioadmin S3_SECRET_KEY=minioadmin
make pipeline
```

`minio-init` creates the `raw`, `bronze`, `silver`, `gold` and `ml` buckets and mirrors `data/lake/raw` into `raw`. This path was written against the DuckDB `httpfs` extension but could not be run in the development sandbox (no Docker daemon), so treat it as untested until you run it.

## The mock data

`data/lake/raw` mimics what source systems would drop off:

| Path (under `data/lake/raw/`) | What | Deliberate mess |
|------|------|-----------------|
| `sales/<chain>/sales_YYYY-MM.csv` | Daily units and price per store and SKU, 9 South African retailers (Dis-Chem, Sanga, Spar, Pick n Pay, Superb Hyper, Crazy Plastics, Cosmetic Connection, Makro, Captain Liquor), 63 stores, Jul 2024 – Nov 2026 | Different column names per chain; Spar, Sanga and Captain Liquor rename `units` → `qty_sold` from 2026-03; Makro and Superb Hyper use `DD/MM/YYYY` and different column names; Pick n Pay and Cosmetic Connection prices like `"R12,49"` with blanks; Dis-Chem and Crazy Plastics add a `till_id` column; duplicates, late-arriving rows, null store ids, returns (negative units), outliers |
| `reference/stores.csv`, `products.csv`, `weather.csv`, `promotions.csv` | Store master, product master (44 products: range, attributes, mock price, caffeine, launch/end date), daily max temperature by region, retailer promo calendar | Chain-specific store ids |
| `survey/respondents.csv`, `ratings.csv`, `choices.csv` | Forum/poll style respondents, 1–5 flavour ratings (~25% of products observed per respondent), 6 choice tasks of 3 products each | Age as `N/A` or `22 yrs`, mixed Y/yes/TRUE booleans, duplicate respondents, flavour names with case and whitespace noise, out-of-range ratings |

### Hidden truth (for validating ML in phase 4)

`data/_truth/ground_truth.json` lives **outside** the lake so ingestion never sees it. Two linked structures drive the data:

- Survey utility: $u_{if}=\beta_f+(W\,\mathbf{x}_i)^\top\mathbf{a}_f$, with choices drawn from a multinomial logit.
- Store sales share: $\text{share}_{s,f}=\operatorname{softmax}_f\!\big(\alpha\,\bar U_{\text{type}(s),f}+\delta_f\big)$, where $\delta_f$ is the *survey-vs-sales gap* (e.g. Original and Watermelon Strawberry Pear over-perform, Tropical Sugar Free and Medium Roast Coffee under-perform).
- Promo lift $=(1-d)^{-\varepsilon}$ with $d=0.2$, $\varepsilon=1.4$ (≈ 1.37×; promo prices dip below R11), plus weekday patterns by store type, month-end payday, summer, heat, and exam-season/holiday swings that scale with each store type's student share.
- Product lifecycle: 13 limited editions with staggered, overlapping 150-day runs (novelty spike, then a hard stop); Vita C Sugar Free (Jun 2025) and Biogen Ultra-C (Mar 2025) ramp up as new ranges.
- Store ranging: each store stocks a random subset of products, with probability by range and store type (e.g. Vita C mostly in pharmacies and supermarkets, 300 ml more in wholesale and liquor stores, Vita C ranges rarely in liquor stores). Store types are assumptions: pharmacy, supermarket, wholesale, liquor, variety, convenience.

`tests/test_mockgen.py` checks determinism, injected issues, the 44-product catalogue, limited-edition time boxing, the promo lift, and that product shares and survey choices recover the hidden structure.

## Layout

```
infra/       docker-compose.yml (MinIO, Postgres)
pipeline/
  mockgen/        mock source-data generators (phase 1)
  lake.py         local-dir or S3 storage abstraction (DuckDB connection + paths)
  bronze.py       raw CSV -> Bronze Parquet
  dbt_switch/     dbt project: bronze views, silver + gold models, seeds, tests
  orchestration/  Dagster assets and definitions
  serving/        Gold -> Parquet export, Gold -> Postgres load
  run_local.py    run the whole DAG without the UI
ml/  api/  dashboard/   placeholders for phases 3-4
tests/       data/ (git-ignored)
```
