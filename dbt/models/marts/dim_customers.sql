-- Dimension: one row per customer (a conformed dimension for the star schema).
select
    customer_id,
    first_name,
    last_name,
    first_name || ' ' || last_name as full_name,
    email,
    city,
    country,
    signup_date
from {{ ref('stg_customers') }}
