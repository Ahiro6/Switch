-- Retailer promo calendar, resolved to store_key and sku.
select
    trim(chain) || '|' || trim(chain_store_id) as store_key,
    trim(sku) as sku,
    try_cast(promo_start as date) as promo_start,
    try_cast(promo_end as date) as promo_end,
    try_cast(discount_pct as integer) as discount_pct
from {{ ref('brz_promotions') }}
where try_cast(promo_start as date) is not null and try_cast(promo_end as date) is not null
