select * from read_parquet('{{ lake_path("bronze", "reference/weather/data.parquet") }}')
