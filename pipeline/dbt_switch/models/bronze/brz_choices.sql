select * from read_parquet('{{ lake_path("bronze", "survey/choices/data.parquet") }}')
