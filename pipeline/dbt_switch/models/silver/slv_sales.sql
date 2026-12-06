-- Clean, typed, de-duplicated sales: one row per store, product and day.
-- Returns and outliers are KEPT and flagged, never silently dropped.
with valid as (
    select * from {{ ref('stg_sales_ranked') }} where reject_reason is null and dup_rank = 1
),
with_median as (
    select *, quantile_cont(units, 0.5) over (partition by store_key, sku) as store_product_median_units
    from valid
)
select
    chain, chain_store_id, store_key, sku, sale_date, units, unit_price,
    units < 0 as is_return,
    -- robust outlier rule: far above this store-product's typical day (and above an absolute floor)
    units > greatest(25, 10 * store_product_median_units) as is_outlier,
    unit_price is null as price_missing,
    strftime(sale_date, '%Y-%m') < _file_month as is_late_arrival,
    _source_file as source_file, _file_month as file_month, _ingested_at as ingested_at
from with_median
