select respondent_id, product_id, rating
from {{ ref('stg_survey_ratings_checked') }}
where reject_reason is null
qualify row_number() over (partition by respondent_id, product_id order by _row_number) = 1
