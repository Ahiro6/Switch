with obs as (
    select sku, min(sale_date) as first_sale_date, max(sale_date) as last_sale_date
    from {{ ref('slv_sales') }} group by 1
)
select
    p.product_id, p.sku, p.product_name, p."range",
    p."range" = 'Limited Edition' as is_limited_edition,
    p.sugar_free = 1 as is_sugar_free, p.vitamin = 1 as has_vitamin_c,
    p.sweetness, p.sourness, p.fruitiness, p.candy_dessert, p.tea_coffee, p.botanical,
    p.caffeine_mg, p.vitamin_c_mg, p.size_ml, p.list_price, p.launch_date, p.end_date,
    o.first_sale_date, o.last_sale_date
from {{ ref('slv_products') }} p
left join obs o using (sku)
