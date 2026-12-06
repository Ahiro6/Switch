-- All chains' raw sales Parquet, unioned by column name (layouts differ per chain).
-- The empty second SELECT guarantees known optional columns exist even before the first file that has them
-- (e.g. layout A renamed units -> qty_sold from 2026-03), so downstream SQL never breaks on schema drift.
select * from read_parquet('{{ lake_path("bronze", "sales/*/*/data.parquet") }}', union_by_name = true, hive_partitioning = false)
union all by name
select cast(null as varchar) as qty_sold where false
