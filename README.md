# MP Scanner

Personal marketplace scanner: memantau marketplace mengikut profil carian, mengumpul listing
yang sepadan ke satu dashboard dan menghasilkan notifikasi.

Status: **Phase 1 — Core Engine** dan **Phase 2 — Web Dashboard** siap. Lihat [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md).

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
apps/web/           Web dashboard (TanStack Start, React, Tailwind CSS)
packages/
├── shared-types/   jenis TypeScript dijana daripada OpenAPI
├── api-client/     klien API bertaip (web dan Android)
└── ui-tokens/      token reka bentuk (warna, radius, motion)
infrastructure/
├── docker/         backend.Dockerfile, web.Dockerfile
├── nginx/          default.conf
└── scripts/        export_openapi.py
docker-compose.yml
```

## Menjalankan dengan Docker Compose

```bash
cp .env.example .env        # tukar POSTGRES_PASSWORD dan tetapkan MPS_AUTH_SECRET_KEY
docker compose up -d --build
docker compose run --rm api python -m core.cli create-user --email anda@contoh.com --name "Nama"
# buka http://localhost:8080 (WEB_PORT) dan log masuk
```

Service: `postgres`, `valkey`, `migrate` (sekali jalan), `api`, `scheduler`, `worker-http`, `nginx`
(dashboard + proxy `/api`).

### Pengguna

Tiada pendaftaran awam. Cipta dan urus pengguna dengan CLI (kata laluan sekurang-kurangnya 10 aksara,
diminta secara interaktif atau dibaca daripada stdin dengan `--password-stdin`):

```bash
python -m core.cli create-user --email anda@contoh.com [--name "Nama"] [--password-stdin]
python -m core.cli set-password --email anda@contoh.com [--password-stdin]
```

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

Contoh (API memerlukan sesi — log masuk dahulu dan simpan cookie):

```bash
uv run python -m core.cli create-user --email anda@contoh.com
curl -c /tmp/mps.cookies -X POST localhost:8000/api/v1/auth/login -H 'content-type: application/json' \
  -d '{"email": "anda@contoh.com", "password": "..."}'
alias api='curl -b /tmp/mps.cookies'
api -X POST localhost:8000/api/v1/searches -H 'content-type: application/json' -d '{
  "name": "iPhone 15 Pro", "keywords": ["iPhone 15 Pro"], "exclude_keywords": ["parts"],
  "price_min": 500, "price_max": 1500, "marketplaces": ["mock"],
  "interval_seconds": 300, "duration_seconds": 86400}'
api -X POST localhost:8000/api/v1/searches/<id>/start
api localhost:8000/api/v1/listings
api localhost:8000/api/v1/notifications
```

### Web dashboard

Keperluan: Node.js 22+ dan npm. Jalankan backend (API, scheduler, worker) seperti di atas, kemudian:

```bash
npm install                 # dari root repo (npm workspaces; versi dikunci dalam package-lock.json)
npm run dev:web             # http://localhost:3000 — /api diproxy ke localhost:8000 (MPS_API_URL)
npm run build:web           # fail statik dalam apps/web/dist/client
npm run generate:types      # jana semula packages/shared-types selepas schema API berubah
```

## Ujian dan semakan

```bash
cd backend
uv run pytest            # unit + integration (integration perlukan PostgreSQL + Valkey)
uv run ruff check .
uv run mypy .
```

Frontend (dari root repo):

```bash
npm run lint                # Biome
npm run typecheck
npm test                    # Vitest: apps/web, packages/api-client, packages/ui-tokens
npm run e2e -w @mp-scanner/web   # Playwright; perlukan backend berjalan dan pengguna ujian
```

E2E menggunakan `MPS_E2E_EMAIL` / `MPS_E2E_PASSWORD` (lalai `demo@example.com` /
`demo-password-123`) dan menjalankan `npm run dev` sendiri, atau menguji URL sedia ada melalui
`MPS_E2E_BASE_URL` (cth. build production di belakang Nginx).

Ujian integrasi menggunakan `MPS_TEST_DATABASE_URL`
(lalai `postgresql+asyncpg://postgres@localhost:5432/mpscanner_test`) dan `MPS_TEST_VALKEY_URL`
(lalai `valkey://localhost:6379/15`). Pangkalan data ujian dikosongkan semasa ujian.
