select respondent_id, task_id, option_1, option_2, option_3, chosen_product_id
from {{ ref('stg_survey_choices_checked') }}
where reject_reason is null
