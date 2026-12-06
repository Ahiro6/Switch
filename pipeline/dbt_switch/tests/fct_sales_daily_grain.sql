-- fct_sales_daily must have exactly one row per date x store x product.
select date, store_key, product_id, count(*) as n
from {{ ref('fct_sales_daily') }} group by 1, 2, 3 having count(*) > 1
