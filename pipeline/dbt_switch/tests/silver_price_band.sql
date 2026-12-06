{{ config(severity='warn') }}
-- Shelf and promo prices should sit in a plausible band (about R9-R14). Warns, does not fail.
select store_key, sku, sale_date, unit_price from {{ ref('slv_sales') }}
where unit_price is not null and (unit_price < 8 or unit_price > 14)
