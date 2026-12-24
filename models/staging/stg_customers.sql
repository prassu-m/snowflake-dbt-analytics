select
    customer_id,
    trim(customer_name) as customer_name,
    trim(city) as city,
    lower(segment) as segment,
    signup_date::date as signup_date
from {{ ref('raw_customers') }}
