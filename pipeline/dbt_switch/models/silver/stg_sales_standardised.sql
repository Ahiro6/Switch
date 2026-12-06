{#
  The four chain file layouts mapped onto one schema. This is the single place that knows
  which chain uses which column names (see seeds/chain_map.csv for chain -> layout).
    A: transaction_date, store_id,  sku,          units | qty_sold (renamed from 2026-03), unit_price
    B: date,             site_code, product_code, qty,                                     price
    C: sale_date,        store_no,  sku,          units,                                   unit_price  ("R12,49")
    D: transaction_date, outlet_id, sku,          units,                                   unit_price (+ till_id)
  Everything is still text here; typing and validation happen in the next model.
#}
with raw as (select * from {{ ref('brz_sales') }}),
map as (select * from {{ ref('chain_map') }}),

a as (
    select m.chain_name as chain, m.date_format, r.store_id as store_id_raw, r.sku as sku_raw,
           r.transaction_date as date_raw, coalesce(r.units, r.qty_sold) as units_raw, r.unit_price as price_raw,
           r._chain_slug, r._source_file, r._row_number, r._file_month, r._ingested_at
    from raw r join map m on m.slug = r._chain_slug and m.layout = 'A'
),
b as (
    select m.chain_name, m.date_format, r.site_code, r.product_code,
           r."date", r.qty, r.price,
           r._chain_slug, r._source_file, r._row_number, r._file_month, r._ingested_at
    from raw r join map m on m.slug = r._chain_slug and m.layout = 'B'
),
c as (
    select m.chain_name, m.date_format, r.store_no, r.sku,
           r.sale_date, r.units, r.unit_price,
           r._chain_slug, r._source_file, r._row_number, r._file_month, r._ingested_at
    from raw r join map m on m.slug = r._chain_slug and m.layout = 'C'
),
d as (
    select m.chain_name, m.date_format, r.outlet_id, r.sku,
           r.transaction_date, r.units, r.unit_price,
           r._chain_slug, r._source_file, r._row_number, r._file_month, r._ingested_at
    from raw r join map m on m.slug = r._chain_slug and m.layout = 'D'
)
select * from a
union all by name select chain_name as chain, date_format, site_code as store_id_raw, product_code as sku_raw,
    "date" as date_raw, qty as units_raw, price as price_raw, _chain_slug, _source_file, _row_number, _file_month, _ingested_at from b
union all by name select chain_name as chain, date_format, store_no as store_id_raw, sku as sku_raw,
    sale_date as date_raw, units as units_raw, unit_price as price_raw, _chain_slug, _source_file, _row_number, _file_month, _ingested_at from c
union all by name select chain_name as chain, date_format, outlet_id as store_id_raw, sku as sku_raw,
    transaction_date as date_raw, units as units_raw, unit_price as price_raw, _chain_slug, _source_file, _row_number, _file_month, _ingested_at from d
