# Phase 0 — Project Setup

> Teaching format: every lesson follows the same 10 sections so you build a
> mental checklist for evaluating any piece of a data platform.

---

## 1. Concept

Phase 0 builds **no data pipeline**. Instead it builds the *foundation* every
pipeline depends on:

- A **reproducible local environment** (Docker Compose) that any engineer can
  start with one command.
- A **shared Python library** (`data_platform`) that centralizes configuration
  and connections so components never drift.
- A **test harness** (pytest) that proves the environment actually works.
- **Documentation and diagrams** that make the system understandable.

The deliverable is a platform skeleton where `docker compose up` gives you a
running PostgreSQL and MinIO, and `pytest` confirms your code can reach them.

---

## 2. Why enterprises use it

In real teams, "it works on my machine" is the enemy. New data engineers may
take days to get a working environment if setup is manual and undocumented.
Enterprises invest in Phase-0-style foundations because:

- **Onboarding speed**: clone + one command = productive.
- **Environment parity**: everyone runs the same versions, reducing "works
  here, breaks in CI" bugs.
- **Testability**: if you can't test connectivity locally, you can't trust
  pipelines built on top.
- **Governance**: config and secrets are externalized from day one.

A weak foundation compounds: every later phase inherits its flaws.

---

## 3. Why these technologies were chosen

- **Docker Compose** — declaratively defines multi-service environments. One
  file, one command, identical for everyone.
- **PostgreSQL** — the world's most popular open-source relational DB; realistic
  stand-in for an operational source system.
- **MinIO** — implements the S3 API exactly, so the object-storage code we write
  locally is the same code that would run against AWS S3 in production.
- **pydantic-settings** — turns environment variables into a typed, validated
  config object, catching mistakes at startup instead of at 3 a.m.
- **pytest** — the de facto Python testing standard; simple, powerful fixtures.

---

## 4. Alternative technologies

| We chose | Alternatives | Why not (for this project) |
| --- | --- | --- |
| Docker Compose | Kubernetes, Podman, Vagrant | K8s is production-grade but heavy for local learning; Compose is the sweet spot. |
| PostgreSQL | MySQL, SQL Server, SQLite | Postgres has the richest features and ecosystem; SQLite isn't a server. |
| MinIO | LocalStack S3, real AWS S3 | MinIO is lightweight and purpose-built for S3 locally; AWS violates the "local only" rule. |
| pydantic-settings | os.environ, dynaconf, Hydra | Typed validation with minimal boilerplate; Hydra is overkill here. |
| pytest | unittest, nose2 | Better fixtures, plugins, and readability. |

---

## 5. Tradeoffs

- **Compose is not production orchestration.** It's perfect locally but doesn't
  give you autoscaling, self-healing, or rolling deploys. That's a later,
  optional cloud phase — not needed to *learn* the concepts.
- **Single-node MinIO/Postgres** lack the durability and HA of managed cloud
  services. Acceptable: we're learning patterns, not running a bank.
- **A shared `data_platform` package** adds a small install step, but prevents
  copy-pasted connection code across Airflow, Spark, and the API.

---

## 6. Folder walkthrough

```
knowledge-assitant/
├── docker-compose.yml        # postgres + minio + bucket bootstrap
├── pyproject.toml            # python deps, pytest, lint config
├── .env / .env.example       # externalized configuration
├── src/data_platform/        # shared library
│   ├── config.py             # typed settings (single source of truth)
│   └── connections.py        # postgres + s3 client factories
├── scripts/dev-setup.sh      # one-command up/down/reset
├── tests/
│   ├── conftest.py           # shared fixtures
│   ├── unit/test_config.py   # fast, no services
│   └── integration/test_platform_health.py  # needs the stack
├── architecture/             # diagrams (see phase-00-diagram.md)
└── docs/                     # these lessons
```

Every other top-level folder (`airflow`, `spark`, `dbt`, `api`, `kafka`,
`storage`, `notebooks`, `sample-data`) has a README describing what will live
there and in which phase it activates.

---

## 7. Implementation

Key ideas in the code:

- **`config.py`** exposes a cached `get_settings()` returning a typed `Settings`
  object. It computes derived values like `postgres_dsn` and `minio_url` so no
  component hand-builds connection strings.
- **`connections.py`** provides `get_postgres_engine()` and `get_s3_client()`.
  Note `pool_pre_ping=True` (survives DB restarts) and the S3 `s3v4` +
  path-style config required by MinIO.
- **`docker-compose.yml`** uses `healthcheck` blocks so dependents can wait for
  *actual* readiness, and a `createbuckets` init container that idempotently
  provisions the medallion buckets (`raw`, `bronze`, `silver`, `gold`).

---

## 8. Testing

Two tiers, separated by pytest markers:

- **Unit** (`pytest -m unit`): validates config logic with no services running.
  Fast enough to run on every save.
- **Integration** (`pytest -m integration`): requires `./scripts/dev-setup.sh up`
  and proves the Python code can query Postgres and list MinIO buckets.

This unit/integration split is a core data-engineering discipline: most logic
should be unit-testable without spinning up infrastructure.

---

## 9. Common mistakes

- **Committing `.env`**: secrets in git history are hard to remove. We commit
  only `.env.example`.
- **Skipping healthchecks**: `depends_on` without `condition: service_healthy`
  starts dependents before the DB is ready, causing flaky pipelines.
- **Reading `os.environ` everywhere**: leads to typos and drift. Centralize in
  `config.py`.
- **Forgetting S3 path-style/`s3v4`**: boto3 defaults can fail against MinIO;
  our client factory sets them correctly.
- **Not installing the package** (`pip install -e .`): tests can't import
  `data_platform` and fail with `ModuleNotFoundError`.

---

## 10. Next step

**Phase 1 — PostgreSQL & Sample Data.** We'll design a realistic operational
schema (customers, orders, products), write a deterministic data generator, and
load it into PostgreSQL. That becomes the first *source system* the platform
ingests from.
