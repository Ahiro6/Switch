{# try_strptime needs a constant format, so dispatch over the formats the chain map may use. #}
{% macro parse_date(raw, fmt) -%}
  case {{ fmt }}
    {%- for f in ['%Y-%m-%d', '%d/%m/%Y'] %}
    when '{{ f }}' then try_cast(try_strptime({{ raw }}, '{{ f }}') as date)
    {%- endfor %}
  end
{%- endmacro %}
