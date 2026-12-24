-- One row per completed order with its successful payments rolled up.
-- Cancelled, refunded and pending orders never reach the marts.
with payments as (
    select
        order_id,
        sum(amount) as paid_amount,
        count(*) as payment_count
    from {{ ref('stg_payments') }}
    where status = 'success'
    group by order_id
)
select
    o.order_id,
    o.customer_id,
    o.product_id,
    o.order_date,
    o.quantity,
    o.unit_price,
    o.order_total,
    coalesce(p.paid_amount, 0) as paid_amount,
    coalesce(p.payment_count, 0) as payment_count
from {{ ref('stg_orders') }} as o
left join payments as p on p.order_id = o.order_id
where o.status = 'completed'
