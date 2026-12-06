{#
  Dense daily fact: one row per store x product x day between that pair's first and last observed sale.
  Stocking (ranging) is not given by any source, so "ranged" is INFERRED as "between first and last sale".
  Days without a sale row become units = 0; days containing an outlier row get units = NULL (unknown), not 0.
#}
with sales as (select * from {{ ref('slv_sales') }}),
pairs as (
    select store_key, sku, min(sale_date) as first_date, max(sale_date) as last_date from sales group by 1, 2
),
spine as (
    select p.store_key, p.sku, d.date
    from pairs p join {{ ref('dim_date') }} d on d.date between p.first_date and p.last_date
),
daily as (
    select
        store_key, sku, sale_date,
        sum(case when not is_return and not is_outlier then units else 0 end) as units_sold,
        sum(case when is_return then -units else 0 end) as units_returned,
        bool_or(is_outlier) as has_outlier,
        avg(unit_price) as unit_price
    from sales group by 1, 2, 3
),
promo_days as (
    select distinct pr.store_key, pr.sku, d.date
    from {{ ref('slv_promotions') }} pr join {{ ref('dim_date') }} d on d.date between pr.promo_start and pr.promo_end
),
typical_price as (
    select s.chain, s.sku, median(s.unit_price) as median_price from sales s where s.unit_price is not null group by 1, 2
)
select
    sp.date,
    sp.store_key,
    dp.product_id,
    case when coalesce(d.has_outlier, false) then null else coalesce(d.units_sold, 0) end as units,
    coalesce(d.units_returned, 0) as units_returned,
    d.sale_date is not null as is_observed,
    coalesce(d.has_outlier, false) as has_outlier,
    pd.date is not null as is_promo,
    d.unit_price,
    -- revenue uses the observed price, falling back to the chain's median price for that product
    case when coalesce(d.has_outlier, false) then null
         else coalesce(d.units_sold, 0) * coalesce(d.unit_price, tp.median_price) end as revenue,
    w.temp_max_c
from spine sp
join {{ ref('dim_product') }} dp on dp.sku = sp.sku
join {{ ref('dim_store') }} ds on ds.store_key = sp.store_key
left join daily d on d.store_key = sp.store_key and d.sku = sp.sku and d.sale_date = sp.date
left join promo_days pd on pd.store_key = sp.store_key and pd.sku = sp.sku and pd.date = sp.date
left join typical_price tp on tp.chain = ds.chain and tp.sku = sp.sku
left join {{ ref('slv_weather') }} w on w.region = ds.region and w.date = sp.date
