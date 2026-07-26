-- Staging: light, non-destructive shaping over the Silver source.
select
    customer_id,
    first_name,
    last_name,
    email,
    city,
    country,
    signup_date
from {{ source('silver', 'customers') }}
