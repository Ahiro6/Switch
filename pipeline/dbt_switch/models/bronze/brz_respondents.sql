select * from read_parquet('{{ lake_path("bronze", "survey/respondents/data.parquet") }}')
