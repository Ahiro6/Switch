with bounds as (
    select min(sale_date) as d0, max(sale_date) as d1 from {{ ref('slv_sales') }}
)
select
    d::date as date,
    year(d) as year,
    month(d) as month,
    date_trunc('month', d)::date as month_start,
    quarter(d) as quarter,
    isodow(d) as iso_weekday,
    dayname(d) as weekday_name,
    isodow(d) >= 6 as is_weekend,
    day(d) >= 25 as is_payday_period,
    month(d) in (5, 6, 10, 11) as is_exam_season,
    -- southern hemisphere seasons
    case when month(d) in (12, 1, 2) then 'summer' when month(d) in (3, 4, 5) then 'autumn'
         when month(d) in (6, 7, 8) then 'winter' else 'spring' end as season
from bounds, generate_series(d0, d1, interval 1 day) as t(d)
