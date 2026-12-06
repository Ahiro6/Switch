-- Month x chain x product grain for trend charts; aggregate further in the API/dashboard.
select
    d.month_start as month,
    s.chain,
    f.product_id,
    p."range",
    sum(f.units) as units,
    sum(f.revenue) as revenue,
    sum(f.units) filter (where f.is_promo) as promo_units,
    count(*) as ranged_store_days
from {{ ref('fct_sales_daily') }} f
join {{ ref('dim_date') }} d on d.date = f.date
join {{ ref('dim_store') }} s on s.store_key = f.store_key
join {{ ref('dim_product') }} p on p.product_id = f.product_id
where f.units is not null
group by 1, 2, 3, 4
