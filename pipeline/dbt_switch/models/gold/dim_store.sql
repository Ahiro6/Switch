select store_key, chain, chain_store_id, store_name, format, region, city, latitude, longitude, open_date
from {{ ref('slv_stores') }}
