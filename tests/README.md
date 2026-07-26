# tests/

pytest test suite for the whole platform.

## Layout

- `conftest.py` — shared fixtures (e.g. `settings`).
- `unit/` — fast, isolated tests with **no** external dependencies.
- `integration/` — tests that require the Docker Compose stack to be running.

## Running

```bash
pytest -m unit          # fast, no services
pytest -m integration   # requires ./scripts/dev-setup.sh up
pytest                   # everything
```

Markers are declared in `pyproject.toml` and enforced with `--strict-markers`.
