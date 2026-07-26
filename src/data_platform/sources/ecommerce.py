"""E-commerce operational schema (the Phase 1 source system).

WHY define the schema in code (SQLAlchemy Core) instead of a loose .sql file:
  * One definition is shared by the seeder, the tests, and (later) extraction
    jobs - no drift between "the DDL" and "what the code expects".
  * `metadata.create_all(checkfirst=True)` is idempotent: safe to run repeatedly.
  * Column types, primary keys, foreign keys, uniqueness, and indexes are all
    declared explicitly, exactly like a real application's data model.

MODELING NOTES (this is a normalized OLTP design, on purpose):
  * OLTP (Online Transaction Processing) systems are normalized to avoid update
    anomalies and keep writes cheap. Orders reference customers by id; line
    items reference orders and products by id.
  * This is the OPPOSITE of the denormalized star schema we'll build in the Gold
    layer with dbt (Phase 6). Understanding that contrast is central to data
    engineering: sources are normalized for writes, analytics models are
    denormalized for reads.
"""

from __future__ import annotations

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    func,
)

# The source system lives in its own Postgres schema. Keeping it separate from
# `public` mirrors how a real app database is namespaced and makes it obvious
# which tables are "source" vs. platform-managed.
SOURCE_SCHEMA = "ecommerce"

# A single MetaData object groups every table so we can create/drop them
# together and introspect them in tests.
metadata = MetaData(schema=SOURCE_SCHEMA)


customers = Table(
    "customers",
    metadata,
    Column("customer_id", Integer, primary_key=True),
    Column("first_name", String(80), nullable=False),
    Column("last_name", String(80), nullable=False),
    # Business-natural unique key. Real systems dedupe customers by email.
    Column("email", String(255), nullable=False, unique=True),
    Column("phone", String(40)),
    Column("city", String(120)),
    Column("country", String(80), nullable=False),
    Column("signup_date", DateTime(timezone=True), nullable=False),
    # Audit columns. `updated_at` is what change-data-capture / incremental
    # ingestion keys off later (Phase 7). Every serious source table has these.
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)


products = Table(
    "products",
    metadata,
    Column("product_id", Integer, primary_key=True),
    # SKU = Stock Keeping Unit, the business-natural product identifier.
    Column("sku", String(40), nullable=False, unique=True),
    Column("name", String(200), nullable=False),
    Column("category", String(80), nullable=False),
    Column("unit_price", Numeric(10, 2), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    CheckConstraint("unit_price >= 0", name="ck_products_price_non_negative"),
)


orders = Table(
    "orders",
    metadata,
    Column("order_id", Integer, primary_key=True),
    # FK to customers. ondelete RESTRICT: you cannot delete a customer who has
    # orders - protecting referential integrity, as an OLTP system should.
    Column(
        "customer_id",
        Integer,
        ForeignKey(f"{SOURCE_SCHEMA}.customers.customer_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    ),
    Column("order_status", String(20), nullable=False),
    Column("order_ts", DateTime(timezone=True), nullable=False, index=True),
    Column("currency", String(3), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    CheckConstraint(
        "order_status in ('PLACED','PAID','SHIPPED','DELIVERED','CANCELLED')",
        name="ck_orders_status_valid",
    ),
)


order_items = Table(
    "order_items",
    metadata,
    Column("order_item_id", Integer, primary_key=True),
    Column(
        "order_id",
        Integer,
        ForeignKey(f"{SOURCE_SCHEMA}.orders.order_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "product_id",
        Integer,
        ForeignKey(f"{SOURCE_SCHEMA}.products.product_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    ),
    Column("quantity", Integer, nullable=False),
    # unit_price is COPIED onto the line item on purpose: the price at time of
    # sale must be preserved even if the product's price changes later. This is
    # a classic OLTP modeling decision (a "point-in-time" snapshot).
    Column("unit_price", Numeric(10, 2), nullable=False),
    CheckConstraint("quantity > 0", name="ck_order_items_qty_positive"),
)


# Convenient ordered list for FK-safe operations (create parents before
# children, truncate/insert children before parents where needed).
ALL_TABLES = [customers, products, orders, order_items]
