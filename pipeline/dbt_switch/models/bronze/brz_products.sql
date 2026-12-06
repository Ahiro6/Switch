select * from read_parquet('{{ lake_path("bronze", "reference/products/data.parquet") }}')
