-- One row per store. store_key is the cross-chain identifier used everywhere downstream.
with ranked as (
    select
        trim(chain) as chain,
        trim(chain_store_id) as chain_store_id,
        trim(store_name) as store_name,
        trim(format) as format,
        trim(region) as region,
        trim(city) as city,
        try_cast(latitude as double) as latitude,
        try_cast(longitude as double) as longitude,
        try_cast(open_date as date) as open_date,
        row_number() over (partition by trim(chain), trim(chain_store_id) order by _row_number) as rn
    from {{ ref('brz_stores') }}
)
select chain || '|' || chain_store_id as store_key, * exclude (rn)
from ranked where rn = 1
