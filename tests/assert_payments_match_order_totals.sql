-- Singular test: fails if a completed order was not paid in full.
select order_id, order_total, paid_amount
from {{ ref('int_order_payments') }}
where abs(order_total - paid_amount) > 0.01
