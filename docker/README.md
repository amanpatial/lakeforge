# docker/

Dockerfiles and Docker Compose **overlays** for individual services.

To keep the root `docker-compose.yml` readable, heavier services added in later
phases (Airflow, Spark, Kafka, the API) will live in overlay files here and be
composed with:

```bash
docker compose -f docker-compose.yml -f docker/airflow.yml up
```

Empty in Phase 0 (only Postgres + MinIO are in the root compose file).
