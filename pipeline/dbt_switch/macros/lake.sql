{# Path inside a lake layer. LAKE_URI=s3:// means one bucket per layer; otherwise a local directory. #}
{% macro lake_path(layer, rest) -%}
  {%- set uri = env_var('LAKE_URI', 'data/lake') -%}
  {%- if uri == 's3://' -%}s3://{{ layer }}/{{ rest }}{%- else -%}{{ uri }}/{{ layer }}/{{ rest }}{%- endif -%}
{%- endmacro %}

{# Use the custom schema name as-is (bronze / silver / gold) instead of <target>_<custom>. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
  {%- if custom_schema_name is none -%}{{ target.schema }}{%- else -%}{{ custom_schema_name | trim }}{%- endif -%}
{%- endmacro %}
