select
    order_id,
    customer_id,
    order_status,
    order_ts,
    currency
from {{ source('silver', 'orders') }}
