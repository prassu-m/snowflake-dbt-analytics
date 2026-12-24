select
    order_id,
    customer_id,
    product_id,
    order_date::date as order_date,
    quantity::integer as quantity,
    unit_price::number(10, 2) as unit_price,
    (quantity * unit_price)::number(12, 2) as order_total,
    lower(status) as status
from {{ ref('raw_orders') }}
