# Phase 1 — Architecture

Phase 1 populates PostgreSQL with a realistic **e-commerce source system** in
the `ecommerce` schema. Nothing is extracted yet — this is the *source* that
later phases read from.

## Where Phase 1 sits

```mermaid
flowchart LR
    subgraph gen [Python: data_platform.sources]
        generator["generator.py\n(deterministic, seeded)"]
        seed["seed.py\n(idempotent loader)"]
    end

    subgraph pg [PostgreSQL - schema: ecommerce]
        customers[(customers)]
        products[(products)]
        orders[(orders)]
        order_items[(order_items)]
    end

    generator --> seed
    seed -->|"TRUNCATE + bulk insert\n(one transaction)"| customers
    seed --> products
    seed --> orders
    seed --> order_items

    customers -.->|"future extraction (Phase 2+)"| lake[(MinIO raw)]
```

## Entity relationships

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : "appears in"
```

## Standard dataset (seed = 42)

| Table | Rows |
| --- | --- |
| `ecommerce.customers` | 500 |
| `ecommerce.products` | 120 |
| `ecommerce.orders` | 2,000 |
| `ecommerce.order_items` | 5,857 |

## Key points

- The source is **normalized** (OLTP) — the opposite of the denormalized star
  schema we build in Gold (Phase 6).
- Audit columns (`created_at`, `updated_at`) exist on mutable tables to enable
  incremental extraction later.
- The platform treats this schema as **read-only**; it extracts *from* it and
  never writes back.
