select
    order_item_id,
    order_id,
    product_id,
    quantity,
    unit_price,
    line_total
from {{ source('silver', 'order_items') }}
