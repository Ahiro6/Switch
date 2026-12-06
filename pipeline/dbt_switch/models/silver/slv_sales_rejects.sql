-- Every bronze sales row that did not make it into slv_sales, with the reason.
select
    coalesce(reject_reason, 'duplicate') as reject_reason,
    chain, chain_store_id, sku, sale_date, units, unit_price,
    _source_file as source_file, _row_number as source_row
from {{ ref('stg_sales_ranked') }}
where reject_reason is not null or dup_rank > 1
