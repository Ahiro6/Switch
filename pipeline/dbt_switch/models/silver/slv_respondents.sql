with parsed as (
    select
        trim(respondent_id) as respondent_id,
        try_cast(regexp_extract(age, '(\d+)', 1) as integer) as age_raw,
        case lower(trim(student)) when '1' then 1 when 'y' then 1 when 'yes' then 1 when 'true' then 1
                                  when '0' then 0 when 'n' then 0 when 'no' then 0 when 'false' then 0 end as student,
        try_cast(sporty as integer) as sporty,
        try_cast(health_conscious as integer) as health_conscious,
        try_cast(adventurous as integer) as adventurous,
        coalesce(nullif(trim(region), ''), 'Unknown') as region,
        trim(source) as source,
        try_cast(survey_date as date) as survey_date,
        row_number() over (partition by trim(respondent_id) order by _row_number) as rn
    from {{ ref('brz_respondents') }}
)
select
    respondent_id,
    case when age_raw between 10 and 100 then age_raw end as age,
    case when age_raw between 10 and 100 then age_raw < 25 end as is_young,
    student, sporty, health_conscious, adventurous, region, source, survey_date
from parsed where rn = 1
