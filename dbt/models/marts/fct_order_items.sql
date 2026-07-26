-- Fact: one row per order line item (the finest sales grain).
-- Foreign keys point at the dimensions; measures are additive.
select
    oi.order_item_id,
    oi.order_id,
    o.customer_id,
    oi.product_id,
    o.order_status,
    o.order_ts,
    o.currency,
    oi.quantity,
    oi.unit_price,
    oi.line_total
from {{ ref('stg_order_items') }} as oi
inner join {{ ref('stg_orders') }} as o
    on oi.order_id = o.order_id
