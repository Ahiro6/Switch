{#
  Survey-vs-sales gap, defined on a like-for-like basis:
    survey_pref_share_p = pick_rate_p / sum_q pick_rate_q           (pick_rate = chosen / shown in choice tasks)
    sales_pref_share_p  = demand_rate_p / sum_q demand_rate_q       (demand_rate = units per ranged store-day, non-promo)
    gap_pp = 100 * (sales_pref_share - survey_pref_share)
  Using units per RANGED store-day removes distribution and lifespan effects, so the gap is about demand
  when the product is on the shelf, not about how many stores carry it. Positive gap = sells better than
  consumers say they want.
#}
with shown as (
    select product_id, count(*) as n_shown from (
        select option_1 as product_id from {{ ref('fct_survey_choice') }}
        union all select option_2 from {{ ref('fct_survey_choice') }}
        union all select option_3 from {{ ref('fct_survey_choice') }}) group by 1
),
picked as (select chosen_product_id as product_id, count(*) as n_picked from {{ ref('fct_survey_choice') }} group by 1),
survey as (
    select s.product_id, p.n_picked::double / s.n_shown as pick_rate
    from shown s join picked p using (product_id)
),
demand as (
    select product_id, avg(units) as demand_rate, count(*) as ranged_store_days
    from {{ ref('fct_sales_daily') }} where units is not null and not is_promo group by 1
),
joined as (
    select p.product_id, p.product_name, p."range", sv.pick_rate, d.demand_rate, d.ranged_store_days
    from {{ ref('dim_product') }} p
    join survey sv using (product_id)
    join demand d using (product_id)
)
select
    product_id, product_name, "range", pick_rate, demand_rate, ranged_store_days,
    pick_rate / sum(pick_rate) over () as survey_pref_share,
    demand_rate / sum(demand_rate) over () as sales_pref_share,
    100 * (demand_rate / sum(demand_rate) over () - pick_rate / sum(pick_rate) over ()) as gap_pp,
    ln((demand_rate / sum(demand_rate) over ()) / (pick_rate / sum(pick_rate) over ())) as log_gap_ratio,
    rank() over (order by pick_rate desc) as rank_survey,
    rank() over (order by demand_rate desc) as rank_sales
from joined
