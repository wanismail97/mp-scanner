# MP Scanner

Personal marketplace scanner: memantau marketplace mengikut profil carian, mengumpul listing
yang sepadan ke satu dashboard dan menghasilkan notifikasi.

Status: **Phase 1 — Core Engine** siap. Lihat [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md).

## Dokumentasi

| Dokumen | Kandungan |
|---------|-----------|
| [`docs/PRD.md`](docs/PRD.md) | Master Blueprint v1.1 (sumber keperluan) |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Service, scheduler, worker, pipeline |
| [`docs/DATABASE.md`](docs/DATABASE.md) | Skema dan migration |
| [`docs/API.md`](docs/API.md) | Endpoint `/api/v1` |
| [`docs/CONNECTORS.md`](docs/CONNECTORS.md) | Connector interface dan dokumentasi setiap connector |
| [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md) | Status fasa dan isu terbuka |

## Struktur

```text
backend/
├── api/            routes, schemas, dependencies
├── core/           config, database, models, logging, Valkey
├── modules/        searches, scheduler, listings, matching, notifications
├── connectors/     base interface, registry, mock
├── workers/        worker engine, router, pipeline, backoff, concurrency
├── migrations/     Alembic
├── tests/          unit + integration
└── main.py         FastAPI app
infrastructure/docker/backend.Dockerfile
docker-compose.yml
```

## Menjalankan dengan Docker Compose

```bash
cp .env.example .env        # tukar POSTGRES_PASSWORD
docker compose up -d --build
curl localhost:8000/healthz
```

Service: `postgres`, `valkey`, `migrate` (sekali jalan), `api`, `scheduler`, `worker-http`.

## Pembangunan tempatan

Keperluan: Python 3.12+, [uv](https://docs.astral.sh/uv/), PostgreSQL 16, Valkey.

```bash
cd backend
uv sync                                   # versi dikunci dalam uv.lock
export MPS_DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/mpscanner
export MPS_VALKEY_URL=valkey://localhost:6379/0
uv run alembic upgrade head
uv run uvicorn main:app --reload          # API
uv run python -m modules.scheduler.main   # scheduler
uv run python -m workers.main --queue http  # worker
```

Contoh:

```bash
curl -X POST localhost:8000/api/v1/searches -H 'content-type: application/json' -d '{
  "name": "iPhone 15 Pro", "keywords": ["iPhone 15 Pro"], "exclude_keywords": ["parts"],
  "price_min": 500, "price_max": 1500, "marketplaces": ["mock"],
  "interval_seconds": 300, "duration_seconds": 86400}'
curl -X POST localhost:8000/api/v1/searches/<id>/start
curl localhost:8000/api/v1/listings
curl localhost:8000/api/v1/notifications
```

## Ujian dan semakan

```bash
cd backend
uv run pytest            # unit + integration (integration perlukan PostgreSQL + Valkey)
uv run ruff check .
uv run mypy .
```

Ujian integrasi menggunakan `MPS_TEST_DATABASE_URL`
(lalai `postgresql+asyncpg://postgres@localhost:5432/mpscanner_test`) dan `MPS_TEST_VALKEY_URL`
(lalai `valkey://localhost:6379/15`). Pangkalan data ujian dikosongkan semasa ujian.
