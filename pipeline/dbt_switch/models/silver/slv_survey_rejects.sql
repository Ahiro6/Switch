select 'ratings' as source_table, reject_reason, respondent_id, flavour_raw as detail, _source_file as source_file, _row_number as source_row
from {{ ref('stg_survey_ratings_checked') }} where reject_reason is not null
union all
select 'choices', reject_reason, respondent_id, 'task ' || coalesce(cast(task_id as varchar), '?'), _source_file, _row_number
from {{ ref('stg_survey_choices_checked') }} where reject_reason is not null
