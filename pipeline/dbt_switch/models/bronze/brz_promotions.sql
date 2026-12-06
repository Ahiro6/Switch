select * from read_parquet('{{ lake_path("bronze", "reference/promotions/data.parquet") }}')
