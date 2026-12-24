{{
    config(
        materialized='incremental',
        unique_key='revenue_date',
        incremental_strategy='merge',
        on_schema_change='sync_all_columns'
    )
}}
select
    order_date as revenue_date,
    count(distinct order_id) as order_count,
    count(distinct customer_id) as customer_count,
    sum(quantity) as units_sold,
    sum(paid_amount)::number(14, 2) as gross_revenue,
    {{ safe_divide('sum(paid_amount)', 'count(distinct order_id)') }}::number(12, 2)
        as avg_order_value
from {{ ref('int_order_payments') }}
{% if is_incremental() %}
where order_date > (select coalesce(max(revenue_date), '1900-01-01'::date) from {{ this }})
{% endif %}
group by order_date
