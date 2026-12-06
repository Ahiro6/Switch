with named as (
    select
        trim(c.respondent_id) as respondent_id,
        try_cast(c.task_id as integer) as task_id,
        c.option_1, c.option_2, c.option_3, c.chosen,
        c._source_file, c._row_number
    from {{ ref('brz_choices') }} c
),
products as (select product_id, name_key from {{ ref('slv_products') }})
select
    n.respondent_id, n.task_id,
    p1.product_id as option_1, p2.product_id as option_2, p3.product_id as option_3, pc.product_id as chosen_product_id,
    n._source_file, n._row_number,
    case
        when p1.product_id is null or p2.product_id is null or p3.product_id is null or pc.product_id is null then 'unmatched_product'
        when pc.product_id not in (p1.product_id, p2.product_id, p3.product_id) then 'chosen_not_shown'
        when s.respondent_id is null then 'unknown_respondent'
    end as reject_reason
from named n
left join products p1 on p1.name_key = lower(trim(regexp_replace(n.option_1, '\s+', ' ', 'g')))
left join products p2 on p2.name_key = lower(trim(regexp_replace(n.option_2, '\s+', ' ', 'g')))
left join products p3 on p3.name_key = lower(trim(regexp_replace(n.option_3, '\s+', ' ', 'g')))
left join products pc on pc.name_key = lower(trim(regexp_replace(n.chosen, '\s+', ' ', 'g')))
left join {{ ref('slv_respondents') }} s on s.respondent_id = n.respondent_id
