select
    p.product_id,
    p.product_name,
    p.category,
    count(distinct o.order_id) as order_count,
    coalesce(sum(o.quantity), 0) as units_sold,
    coalesce(sum(o.paid_amount), 0)::number(14, 2) as gross_revenue,
    rank() over (order by coalesce(sum(o.paid_amount), 0) desc) as revenue_rank
from {{ ref('stg_products') }} as p
left join {{ ref('int_order_payments') }} as o on o.product_id = p.product_id
group by p.product_id, p.product_name, p.category
