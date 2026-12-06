select try_cast(date as date) as date, trim(region) as region, try_cast(temp_max_c as double) as temp_max_c
from {{ ref('brz_weather') }}
where try_cast(date as date) is not null
