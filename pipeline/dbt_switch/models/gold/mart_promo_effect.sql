-- Average units per ranged store-day on promo vs non-promo days. The promo calendar covers zero-sale days,
-- so the ratio is not biased by only seeing days that sold.
with base as (
    select f.is_promo, f.units, p.product_id, p.product_name, p."range"
    from {{ ref('fct_sales_daily') }} f join {{ ref('dim_product') }} p using (product_id)
    where f.units is not null
),
lvl as (
    select 'overall' as scope, 'all products' as name, is_promo, units from base
    union all select 'range', "range", is_promo, units from base
    union all select 'product', product_name, is_promo, units from base
)
select
    scope, name,
    avg(units) filter (where is_promo) as avg_units_promo,
    avg(units) filter (where not is_promo) as avg_units_non_promo,
    avg(units) filter (where is_promo) / nullif(avg(units) filter (where not is_promo), 0) as promo_lift,
    count(*) filter (where is_promo) as promo_days,
    count(*) filter (where not is_promo) as non_promo_days
from lvl group by 1, 2
