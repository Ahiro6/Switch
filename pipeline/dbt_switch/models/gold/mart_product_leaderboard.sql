-- One row per product: how it sells, whether it is growing, how widely it is stocked, and what consumers say.
-- "last 90d" / "prev 90d" are measured back from the latest date in the data, not today.
with bounds as (select max(date) as max_d from {{ ref('fct_sales_daily') }}),
sales as (
    select f.*, b.max_d from {{ ref('fct_sales_daily') }} f, bounds b where f.units is not null
),
agg as (
    select
        product_id,
        sum(units) as units_total,
        sum(revenue) as revenue_total,
        count(*) as ranged_store_days,
        sum(units) / count(*) as avg_units_per_ranged_store_day,
        sum(units) filter (where date > max_d - 90) as units_last_90d,
        sum(units) filter (where date <= max_d - 90 and date > max_d - 180) as units_prev_90d,
        count(distinct store_key) filter (where date > max_d - 90 and units > 0) as stores_selling_90d
    from sales group by 1
),
ratings as (select product_id, avg(rating) as avg_rating, count(*) as n_ratings from {{ ref('fct_survey_rating') }} group by 1),
shown as (
    select product_id, count(*) as n_shown from (
        select option_1 as product_id from {{ ref('fct_survey_choice') }}
        union all select option_2 from {{ ref('fct_survey_choice') }}
        union all select option_3 from {{ ref('fct_survey_choice') }}) group by 1
),
picked as (select chosen_product_id as product_id, count(*) as n_picked from {{ ref('fct_survey_choice') }} group by 1),
n_stores as (select count(*) as n from {{ ref('dim_store') }})
select
    p.product_id, p.product_name, p."range", p.is_limited_edition,
    coalesce(a.units_total, 0) as units_total,
    coalesce(a.revenue_total, 0) as revenue_total,
    a.units_total / sum(a.units_total) over () as share_of_units,
    rank() over (order by a.units_total desc nulls last) as rank_units,
    rank() over (partition by p."range" order by a.units_total desc nulls last) as rank_in_range,
    a.units_last_90d, a.units_prev_90d,
    case when a.units_prev_90d > 0 then a.units_last_90d::double / a.units_prev_90d - 1 end as growth_90d,
    a.avg_units_per_ranged_store_day,
    a.stores_selling_90d::double / n.n as numeric_distribution_90d,
    r.avg_rating, r.n_ratings,
    pk.n_picked::double / nullif(sh.n_shown, 0) as survey_pick_rate
from {{ ref('dim_product') }} p
cross join n_stores n
left join agg a using (product_id)
left join ratings r using (product_id)
left join shown sh using (product_id)
left join picked pk using (product_id)
