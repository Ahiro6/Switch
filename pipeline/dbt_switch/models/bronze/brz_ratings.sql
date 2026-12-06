select * from read_parquet('{{ lake_path("bronze", "survey/ratings/data.parquet") }}')
