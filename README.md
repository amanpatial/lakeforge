# Enterprise Data Platform

A local, production-grade **Modern Data Engineering Platform** that powers both
analytics and AI. It is built incrementally, phase by phase, using the same
technologies and patterns you would find in a real enterprise data team.

The primary learning objective is **Data Engineering** (~80%). AI (~20%) is
treated purely as a *consumer* of the platform.

---

## What we are building

An end-to-end platform that can:

- Ingest structured and unstructured enterprise data
- Process data in batch and via streaming
- Store data in a **Lakehouse** using the **medallion architecture** (Bronze / Silver / Gold)
- Transform data into business models with dbt
- Expose data for analytics (APIs + dashboards)
- Expose data for AI (a simple RAG application)

Everything runs **locally via Docker Compose**. No cloud services.

---

## Technology stack

| Concern | Technology | Introduced in |
| --- | --- | --- |
| Language | Python | Phase 0 |
| Operational DB / warehouse | PostgreSQL | Phase 0 / 1 |
| Object storage (data lake) | MinIO (S3-compatible) | Phase 0 / 2 |
| Orchestration | Apache Airflow | Phase 3 |
| Distributed processing | Apache Spark (PySpark) | Phase 4 |
| Lakehouse table format | Apache Iceberg | Phase 5 |
| Transformation / modeling | dbt Core | Phase 6 |
| Streaming | Apache Kafka | Phase 7 |
| API | FastAPI | Phase 8 |
| Analytics | Dashboards | Phase 9 |
| AI | fastembed + Qdrant + RAG (local) | Phase 10 |
| Containerization | Docker + Docker Compose | Phase 0 |
| Testing | pytest | Phase 0 |

---

## Architecture (target)

```mermaid
flowchart LR
    subgraph sources [Data Sources]
        postgres[(PostgreSQL)]
        rest_api[REST APIs]
        files[CSV / JSON / PDF]
    end
    subgraph ingestion [Ingestion]
        airflow[Airflow]
        kafka[Kafka]
    end
    minio[(MinIO / Raw)]
    spark[Spark]
    subgraph lake [Lakehouse - Iceberg]
        bronze[(Bronze)]
        silver[(Silver)]
        gold[(Gold)]
    end
    dbt[dbt Core]
    subgraph serving [Serving]
        api[FastAPI]
        dash[Dashboards]
        rag[RAG]
    end

    postgres & rest_api & files --> airflow --> minio
    kafka --> minio
    minio --> spark --> bronze --> silver
    silver --> dbt --> gold
    gold --> api & dash & rag
```

See [`architecture/`](architecture/) for per-phase diagrams.

---

## Quickstart (Phase 0)

Prerequisites: Docker, Docker Compose, Python 3.9+.

```bash
# 1. Create your local env file (once)
cp .env.example .env

# 2. Start PostgreSQL + MinIO and create the medallion buckets
./scripts/dev-setup.sh up

# 3. Install the Python package + dev tools
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# 4. Run the tests
pytest -m unit          # fast, no services required
pytest -m integration   # requires the stack from step 2
pytest                   # everything

# 5. (Phase 1) Load the e-commerce source data into PostgreSQL
python -m data_platform.sources.seed

# 6. (Phase 2) Extract sources and land them in the MinIO raw bucket
python -m data_platform.ingestion.extract_raw

# 7. (Phase 3) Or orchestrate the extraction with Airflow (builds + starts it)
./scripts/dev-setup.sh airflow

# 8. (Phase 4) Build the Bronze layer with Spark (reads raw, writes Parquet)
./scripts/dev-setup.sh spark
docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \
    /opt/app/spark/jobs/build_bronze.py --ingest-date $(date -u +%F)

# 9. (Phase 5) Build the Silver layer as Iceberg tables (typed, ACID, time travel)
docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \
    /opt/app/spark/jobs/build_silver.py --ingest-date $(date -u +%F)

# 10. (Phase 6) Build the Gold star schema with dbt (starts Thrift Server + dbt)
./scripts/dev-setup.sh dbt
docker exec dp_dbt dbt build

# 11. (Phase 7) Stream a clickstream through Kafka into a Bronze Iceberg table
./scripts/dev-setup.sh kafka
python -m data_platform.streaming.producer --count 2000        # host venv: pip install -e ".[dev,streaming]"
docker exec dp_spark /opt/spark/bin/spark-submit --master 'local[*]' \
    /opt/app/spark/jobs/stream_clickstream_bronze.py

# 12. (Phase 8) Serve the Gold marts + streaming Bronze via a REST API
./scripts/dev-setup.sh api
curl http://localhost:8000/analytics/revenue-by-category    # or open http://localhost:8000/docs

# 13. (Phase 9) Explore the data visually in a dashboard
./scripts/dev-setup.sh dashboard
open http://localhost:8501

# 14. (Phase 10) Semantic search + RAG over products and knowledge base
./scripts/dev-setup.sh ai
curl "http://localhost:8000/ai/ask?q=what%20is%20the%20return%20policy"
open http://localhost:6333/dashboard    # Qdrant vector DB UI
```

**Full recreate guide:** [`docs/RUNBOOK.md`](docs/RUNBOOK.md)
**Advanced topics (planning only):** [`docs/ADVANCED-ROADMAP.md`](docs/ADVANCED-ROADMAP.md)

Handy URLs once the stack is up:

- MinIO console: <http://localhost:9001> (user/pass from `.env`)
- PostgreSQL: `localhost:5432`
- Airflow UI (after `dev-setup.sh airflow`): <http://localhost:8080> (admin / admin)
- Spark application UI (while a job runs, after `dev-setup.sh spark`): <http://localhost:4040>
- Spark Thrift Server / HiveServer2 (after `dev-setup.sh dbt`): `localhost:10000`
- Kafka broker (after `dev-setup.sh kafka`): `localhost:9092` (host) / `kafka:29092` (internal)
- Data API + Swagger UI (after `dev-setup.sh api`): <http://localhost:8000> / <http://localhost:8000/docs>
- Analytics dashboard (after `dev-setup.sh dashboard`): <http://localhost:8501>
- Qdrant dashboard (after `dev-setup.sh ai`): <http://localhost:6333/dashboard>

Stop the stack (keep data): `./scripts/dev-setup.sh down`
Wipe everything: `./scripts/dev-setup.sh reset`

---

## Repository layout

| Folder | Purpose |
| --- | --- |
| [`docs/`](docs/) | Concept guides and per-phase lessons |
| [`architecture/`](architecture/) | Architecture & data model diagrams |
| [`src/data_platform/`](src/data_platform/) | Shared Python library (config, connections) |
| [`airflow/`](airflow/) | DAGs and orchestration |
| [`spark/`](spark/) | PySpark processing jobs |
| [`dbt/`](dbt/) | dbt Core project (Gold models) |
| [`api/`](api/) | FastAPI serving layer |
| [`storage/`](storage/) | Object storage setup & policies |
| [`kafka/`](kafka/) | Streaming producers/consumers |
| [`tests/`](tests/) | Unit + integration tests |
| [`docker/`](docker/) | Dockerfiles & compose overlays |
| [`scripts/`](scripts/) | Setup & operational scripts |
| [`notebooks/`](notebooks/) | Exploratory notebooks |
| [`sample-data/`](sample-data/) | Generated sample datasets |

---

## Phases

| Phase | Topic | Status |
| --- | --- | --- |
| 0 | Project setup: Docker, Git, structure, docs | ✅ Complete |
| 1 | PostgreSQL sample data & generation | ✅ Complete |
| 2 | MinIO object storage & raw data | ✅ Complete |
| 3 | Airflow ETL orchestration | ✅ Complete |
| 4 | Spark transformations & partitioning (Bronze) | ✅ Complete |
| 5 | Apache Iceberg lakehouse (Silver) | ✅ Complete |
| 6 | dbt business models (Gold star schema) | ✅ Complete |
| 7 | Apache Kafka streaming ingestion | ✅ Complete |
| 8 | FastAPI serving layer (analytics API) | ✅ Complete |
| 9 | Analytics dashboard (Streamlit) | ✅ Complete |
| 10 | AI: embeddings, Qdrant, RAG | ✅ Complete |

Each phase lesson lives in [`docs/`](docs/). Start with
[`docs/phase-00-project-setup.md`](docs/phase-00-project-setup.md).

For end-to-end recreation see [`docs/RUNBOOK.md`](docs/RUNBOOK.md).
For the latest verification results see [`docs/VERIFICATION-REPORT.md`](docs/VERIFICATION-REPORT.md).
For advanced/production topics see [`docs/ADVANCED-ROADMAP.md`](docs/ADVANCED-ROADMAP.md).
