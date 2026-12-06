with bounds as (select max(date) as max_d from {{ ref('fct_sales_daily') }}),
s as (select f.*, b.max_d from {{ ref('fct_sales_daily') }} f, bounds b where f.units is not null),
agg as (
    select
        store_key,
        sum(units) as units_total, sum(revenue) as revenue_total,
        count(distinct date) as trading_days,
        sum(units) filter (where date > max_d - 90) as units_last_90d,
        sum(units) filter (where date <= max_d - 90 and date > max_d - 180) as units_prev_90d,
        count(distinct product_id) filter (where date > max_d - 90 and units > 0) as products_selling_90d
    from s group by 1
),
top_product as (
    select store_key, arg_max(product_id, units_p) as top_product_id
    from (select store_key, product_id, sum(units) as units_p from s group by 1, 2) group by 1
)
select
    d.store_key, d.chain, d.store_name, d.format, d.region, d.city, d.latitude, d.longitude,
    a.units_total, a.revenue_total, a.units_total::double / a.trading_days as avg_units_per_day,
    a.units_last_90d, a.units_prev_90d,
    case when a.units_prev_90d > 0 then a.units_last_90d::double / a.units_prev_90d - 1 end as growth_90d,
    a.products_selling_90d, tp.top_product_id, p.product_name as top_product_name,
    rank() over (order by a.units_total desc nulls last) as rank_units
from {{ ref('dim_store') }} d
left join agg a using (store_key)
left join top_product tp using (store_key)
left join {{ ref('dim_product') }} p on p.product_id = tp.top_product_id
