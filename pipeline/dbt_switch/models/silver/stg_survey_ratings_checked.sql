select
    trim(r.respondent_id) as respondent_id,
    p.product_id,
    try_cast(r.rating as integer) as rating,
    r.flavour as flavour_raw,
    r._source_file, r._row_number,
    case
        when p.product_id is null then 'unmatched_product'
        when try_cast(r.rating as integer) is null or try_cast(r.rating as integer) not between 1 and 5 then 'rating_out_of_range'
        when s.respondent_id is null then 'unknown_respondent'
    end as reject_reason
from {{ ref('brz_ratings') }} r
left join {{ ref('slv_products') }} p on p.name_key = lower(trim(regexp_replace(r.flavour, '\s+', ' ', 'g')))
left join {{ ref('slv_respondents') }} s on s.respondent_id = trim(r.respondent_id)
