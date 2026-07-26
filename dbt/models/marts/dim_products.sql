-- Dimension: one row per product.
select
    product_id,
    sku,
    product_name,
    category,
    unit_price as list_price
from {{ ref('stg_products') }}
