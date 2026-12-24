select
    product_id,
    trim(product_name) as product_name,
    trim(category) as category,
    list_price::number(10, 2) as list_price
from {{ ref('raw_products') }}
