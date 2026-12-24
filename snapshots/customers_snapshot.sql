{% snapshot customers_snapshot %}
{{
    config(
        target_schema='snapshots',
        unique_key='customer_id',
        strategy='check',
        check_cols=['segment', 'city']
    )
}}
select customer_id, customer_name, city, segment, signup_date
from {{ ref('stg_customers') }}
{% endsnapshot %}
