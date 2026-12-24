select
    c.customer_id,
    c.customer_name,
    c.city,
    c.segment,
    count(distinct o.order_id) as order_count,
    coalesce(sum(o.paid_amount), 0)::number(14, 2) as lifetime_value,
    min(o.order_date) as first_order_date,
    max(o.order_date) as last_order_date
from {{ ref('stg_customers') }} as c
left join {{ ref('int_order_payments') }} as o on o.customer_id = c.customer_id
group by c.customer_id, c.customer_name, c.city, c.segment
