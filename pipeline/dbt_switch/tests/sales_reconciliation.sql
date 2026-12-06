-- Every bronze sales row must end up either in slv_sales or in slv_sales_rejects. Returns a row on mismatch.
with b as (select count(*) as n from {{ ref('brz_sales') }}),
s as (select count(*) as n from {{ ref('slv_sales') }}),
r as (select count(*) as n from {{ ref('slv_sales_rejects') }})
select b.n as bronze_rows, s.n as silver_rows, r.n as reject_rows
from b, s, r where b.n <> s.n + r.n
