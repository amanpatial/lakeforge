"""Source systems the platform ingests FROM.

In Phase 1 this contains a realistic e-commerce operational database
(customers, products, orders, order_items) living in the `ecommerce` schema of
PostgreSQL. The platform treats this as an immutable *source* - it reads from
it, never mutates it.
"""
