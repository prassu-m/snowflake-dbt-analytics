-- Deduplicate re-delivered payment rows, keeping the latest load per payment_id.
select
    payment_id,
    order_id,
    payment_date::date as payment_date,
    amount::number(12, 2) as amount,
    lower(payment_method) as payment_method,
    lower(status) as status
from {{ ref('raw_payments') }}
qualify row_number() over (
    partition by payment_id order by loaded_at desc
) = 1
