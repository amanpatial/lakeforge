# Phase 2 — Architecture

Phase 2 adds the first pipeline step: **Extract → Store Raw**. Source data is
landed, unmodified, into the MinIO `raw` bucket under dated partitions.

## Data flow

```mermaid
flowchart LR
    subgraph sources [Sources]
        pg[(PostgreSQL\necommerce schema)]
        files["Files\nCSV / JSON / PDF"]
        apis["Mock APIs\ncurrency / weather"]
        systems["Mock systems\nGitHub / Jira"]
    end

    subgraph ingest [data_platform.ingestion.extract_raw]
        extract["extract_postgres_tables\n(rows -> JSONL)"]
        land["land_files\n(original bytes)"]
    end

    subgraph raw [MinIO - raw bucket]
        direction TB
        p1["postgres_ecommerce/&lt;table&gt;/\ningest_date=YYYY-MM-DD/*.jsonl"]
        p2["files|currency_api|weather_api|github|jira/\n&lt;dataset&gt;/ingest_date=YYYY-MM-DD/*"]
    end

    pg --> extract --> p1
    files --> land
    apis --> land
    systems --> land
    land --> p2
```

## Raw zone key layout

```
{source_system}/{dataset}/ingest_date=YYYY-MM-DD/{filename}
```

| Source system | Dataset | Format | Example object |
| --- | --- | --- | --- |
| postgres_ecommerce | customers, products, orders, order_items | JSONL | `postgres_ecommerce/orders/ingest_date=.../orders.jsonl` |
| files | marketing_campaigns | CSV | `files/marketing_campaigns/ingest_date=.../marketing_campaigns.csv` |
| files | company_handbook | PDF | `files/company_handbook/ingest_date=.../company_handbook.pdf` |
| currency_api | currency_rates | JSON | `currency_api/currency_rates/ingest_date=.../currency_rates.json` |
| weather_api | weather | JSON | `weather_api/weather/ingest_date=.../weather.json` |
| github | commits | JSON | `github/commits/ingest_date=.../github_commits.json` |
| jira | issues | JSON | `jira/issues/ingest_date=.../jira_issues.json` |

## Principles enforced here

- **Immutability** — raw is an exact copy; no cleaning or casting.
- **Partitioning** — `ingest_date=` enables partition pruning downstream.
- **Idempotency** — overwrite-by-key replaces a partition cleanly on re-run.
- **Storage/compute separation** — data rests cheaply in MinIO; Spark (Phase 4)
  brings compute to it.
