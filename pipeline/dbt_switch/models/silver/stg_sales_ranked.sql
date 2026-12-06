-- Types the standardised rows, assigns at most one reject reason (first failing rule wins),
-- and ranks rows with the same natural key so that all but one can be rejected as duplicates.
with typed as (
    select
        chain,
        nullif(trim(store_id_raw), '') as chain_store_id,
        upper(trim(sku_raw)) as sku,
        {{ parse_date('date_raw', 'date_format') }} as sale_date,
        try_cast(units_raw as integer) as units,
        -- "R12,49" -> 12.49; blank -> null
        try_cast(replace(replace(trim(price_raw), 'R', ''), ',', '.') as decimal(8, 2)) as unit_price,
        _chain_slug, _source_file, _row_number, _file_month, _ingested_at
    from {{ ref('stg_sales_standardised') }}
),
checked as (
    select
        t.*,
        t.chain || '|' || t.chain_store_id as store_key,
        case
            when t.chain_store_id is null then 'missing_store_id'
            when t.sale_date is null then 'unparseable_date'
            when t.units is null then 'unparseable_units'
            when s.store_key is null then 'unknown_store'
            when p.sku is null then 'unknown_sku'
        end as reject_reason
    from typed t
    left join {{ ref('slv_stores') }} s on s.store_key = t.chain || '|' || t.chain_store_id
    left join {{ ref('slv_products') }} p on p.sku = t.sku
)
select
    *,
    row_number() over (
        partition by store_key, sku, sale_date, (reject_reason is null)
        -- keep the row from the latest file; ties broken by position
        order by _file_month desc, _ingested_at desc, _row_number
    ) as dup_rank
from checked
