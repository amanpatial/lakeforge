-- Fact: one row per order (order-grain aggregate rolled up from line items).
with items as (
    select
        order_id,
        count(*) as num_line_items,
        sum(quantity) as total_quantity,
        sum(line_total) as order_total
    from {{ ref('stg_order_items') }}
    group by order_id
)

select
    o.order_id,
    o.customer_id,
    o.order_status,
    o.order_ts,
    o.currency,
    coalesce(i.num_line_items, 0) as num_line_items,
    coalesce(i.total_quantity, 0) as total_quantity,
    coalesce(i.order_total, cast(0 as decimal(12, 2))) as order_total
from {{ ref('stg_orders') }} as o
left join items as i
    on o.order_id = i.order_id
