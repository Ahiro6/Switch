select sum(survey_pref_share) as s, sum(sales_pref_share) as t from {{ ref('mart_survey_vs_sales_gap') }}
having abs(sum(survey_pref_share) - 1) > 1e-9 or abs(sum(sales_pref_share) - 1) > 1e-9
