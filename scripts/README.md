# scripts/

Operational helper scripts.

## Contents

- `dev-setup.sh` — bring the platform up/down/reset with one command:
  - `./scripts/dev-setup.sh up` — start services + create buckets
  - `./scripts/dev-setup.sh down` — stop (keep data)
  - `./scripts/dev-setup.sh reset` — stop + delete data volumes

Later phases add data-generation and pipeline-trigger scripts here.
