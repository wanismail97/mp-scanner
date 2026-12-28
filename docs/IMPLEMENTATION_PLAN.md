# Implementation Plan — MP Scanner

Mengikut blueprint seksyen 13 dan 16: satu fasa disiapkan dan diuji sebelum fasa seterusnya.

| Fasa | Status |
|------|--------|
| Phase 1 — Core Engine | **Siap** (diluluskan pemilik) |
| Phase 2 — Web Dashboard | **Siap** (menunggu semakan pemilik) |
| Phase 3 — Android App | Belum bermula |
| Phase 4 — Automated Marketplace Connectors | Belum bermula |
| Phase 5 — Intelligence | Belum bermula |

## Phase 1 — Core Engine

| Item blueprint | Status | Lokasi |
|----------------|--------|--------|
| Setup FastAPI | ✅ | `backend/main.py`, `backend/api/` |
| Setup PostgreSQL | ✅ | `backend/core/database.py`, `backend/core/models.py`, `docker-compose.yml` |
| Database migrations | ✅ | `backend/migrations/versions/0001_initial_schema.py` |
| Setup Valkey | ✅ | `backend/core/queue.py`, `docker-compose.yml` |
| Build scheduler service | ✅ | `backend/modules/scheduler/` |
| Build worker engine | ✅ | `backend/workers/` |
| Build connector interface | ✅ | `backend/connectors/base/` |
| Build mock connector | ✅ | `backend/connectors/mock/` |
| Build listing normalizer | ✅ | `backend/modules/listings/normalizer.py` |
| Build deduplication | ✅ | `backend/modules/listings/dedup.py` |
| Build matching engine | ✅ | `backend/modules/matching/` |
| Build notification events | ✅ | `backend/modules/notifications/` |
| Add automated tests | ✅ | `backend/tests/`, `backend/connectors/mock/tests/` (54 ujian) |

**Hasil yang disahkan:** sistem menerima carian melalui API, scheduler mencipta scan job,
worker menjalankan mock connector, listing dinormalisasi, dinyahduplikasi dan disimpan,
padanan dikira, dan event notifikasi dihasilkan sekali sahaja.

### Liputan acceptance criteria (blueprint 14) dalam Phase 1

| Fungsi | Ujian |
|--------|-------|
| Search — dicipta dan disimpan | `test_api.py::test_create_and_get_search`, `test_update_and_delete` |
| Scheduler — ikut jadual | `test_engine.py::test_full_scan_flow`, `test_missed_slots_collapse_after_downtime` |
| Duration — tamat ikut tempoh | `test_engine.py::test_duration_expiry` |
| Worker — tanpa pertindihan | `test_engine.py::test_scheduler_idempotent_slots_and_no_overlap`, `test_connector_concurrency_limit` |
| Connector — health status | `test_api.py::test_marketplaces_and_connectors` |
| Parser — listing dinormalisasi | `tests/unit/test_normalizer.py`, `connectors/mock/tests/` |
| Deduplication | `test_engine.py::test_rescan_does_not_duplicate`, `test_dedup_by_url_and_fingerprint_without_external_id`, `test_one_listing_many_profiles` |
| Matching — harga & keyword tepat | `tests/unit/test_matching.py` |
| Notification — dihantar sekali | `test_engine.py::test_rescan_does_not_duplicate`, `test_price_drop_and_update_events` |
| Recovery — pulih selepas restart | `test_engine.py::test_recovery_after_worker_crash`, `test_lost_queue_entry_is_redispatched` |
| History — scan & listing dijejak | `test_engine.py::test_full_scan_flow` (runs, price history) |
| Timeout / retry / pause | `test_job_timeout`, `test_retry_with_backoff_then_success`, `test_permanent_failure_emits_connector_error`, `test_pause_stops_running_job_immediately` |

Android dan Web (push notification, pengurusan melalui UI) ialah Phase 2 dan 3.

### Isu yang belum selesai / untuk fasa seterusnya

1. ~~**Authentication**~~ — siap dalam Phase 2.
2. **Penghantaran notifikasi** (FCM, web realtime WebSocket/SSE, Telegram) — Phase 2/3/5. Phase 1 hanya menyimpan event dalam inbox (`status = pending`).
3. **Browser worker** — kod routing dan `--queue browser` sedia; service `worker-browser` (Playwright + Chromium) serta `backend/browser/` ditambah dalam Phase 4 bersama connector pertama yang memerlukannya.
4. **Deployment penuh** — ~~Nginx dan web~~ (siap dalam Phase 2); backup automatik PostgreSQL dan monitoring CPU/RAM/storage belum disediakan (blueprint 15). Docker Compose Phase 1 sudah ada health check, restart policy, resource limit, log rotation, persistent volume dan konfigurasi environment.
5. **Docker image belum dibina dalam persekitaran pembangunan ini** (tiada Docker daemon). `docker compose config` sah; service diuji sebagai proses biasa terhadap PostgreSQL 16 dan pelayan serasi Redis/Valkey.
6. **Ujian integrasi dijalankan terhadap Redis 7** (protokol serasi Valkey) kerana binari Valkey tiada dalam persekitaran ini.
7. **Padanan lokasi** — tanpa koordinat, padanan berdasarkan teks negeri/bandar; listing yang hanya menyebut nama bandar lain dalam negeri yang sama mungkin ditolak. Geocoding belum dirancang dalam blueprint.
8. ~~**`packages/` dan `apps/`**~~ — `apps/web` dan `packages/` dicipta dalam Phase 2; `apps/android` dalam Phase 3.

## Phase 2 — Web Dashboard

| Item blueprint | Status | Lokasi |
|----------------|--------|--------|
| TanStack Start setup | ✅ | `apps/web/vite.config.ts`, `apps/web/app/`, npm workspaces (`package.json`) |
| Authentication | ✅ | `backend/core/security.py`, `backend/api/routes/auth.py`, `backend/core/cli.py`, migration `0002`, `apps/web/routes/login.tsx`, `apps/web/routes/_app.tsx` |
| Dashboard | ✅ | `apps/web/routes/_app/index.tsx` (Overview) |
| Search Manager | ✅ | `apps/web/routes/_app/searches/`, `apps/web/features/searches/` (borang New Scan 11.4, edit, padam) |
| Scan Scheduler UI | ✅ | Interval/tempoh dalam borang; Start / Pause / Resume / Restart; ringkasan jadual (`ScheduleSummary`) |
| Listing feed | ✅ | `apps/web/routes/_app/discover.tsx`, `listings/$listingId.tsx`, `watchlist.tsx` |
| Scan history | ✅ | `apps/web/routes/_app/history.tsx`, sejarah per carian; `GET /runs` |
| Marketplace management | ✅ | `apps/web/routes/_app/marketplaces.tsx`; `PATCH /marketplaces/{id}`; scheduler melangkau marketplace dinyahaktif |
| Connector health | ✅ | `apps/web/routes/_app/connectors.tsx`; health check, dry-run test, tetapan (`PATCH /connectors/{id}`) |

**Hasil yang disahkan:** semua fungsi pengurusan boleh digunakan melalui Web — log masuk, cipta
carian, mula/jeda/sambung, lihat padanan dan sejarah harga, watchlist, sejarah scan, aktif/nyahaktif
marketplace dan connector, health check dan ujian connector.

Ujian:

- Backend: 64 ujian pytest (termasuk `tests/integration/test_auth.py`, `test_web_endpoints.py`).
- Frontend unit (Vitest): `apps/web/tests/unit/` (borang, format, input keyword), `packages/api-client`,
  `packages/ui-tokens` (tokens.css selari dengan sumber).
- E2E (Playwright, `apps/web/tests/e2e/dashboard.spec.ts`): dijalankan terhadap backend sebenar,
  melalui Vite dev server dan juga build production di belakang Nginx.

### Isu yang belum selesai / untuk fasa seterusnya (Phase 2)

1. **Realtime** — blueprint menyenaraikan WebSocket/SSE sebagai teknologi realtime, tetapi tidak sebagai
   item Phase 2. Dashboard menggunakan polling (10–30 s). WebSocket/SSE boleh ditambah apabila pemilik bersetuju.
2. **Web notification** (blueprint 9.2) — notifikasi dipaparkan dalam kad "Alerts" di Overview (dibaca daripada
   inbox). Tiada endpoint "tanda sudah dibaca" dalam blueprint seksyen 10, jadi kiraan "Unread" tidak berkurang.
   Notifikasi pelayar (Web Push) belum dibina.
3. **Imej web dan Nginx belum dibina dengan Docker** (tiada daemon). Konfigurasi Nginx diuji dengan Nginx 1.24
   tempatan terhadap build production dan API sebenar; ujian e2e lulus melaluinya.
4. **HTTPS** — Nginx mendengar pada HTTP (`WEB_PORT`, lalai 8080). TLS (cth. Certbot) termasuk dalam
   kerja deployment production (blueprint 15). Tetapkan `MPS_AUTH_COOKIE_SECURE=true` apabila HTTPS aktif.
5. **Mock connector** menjana `item_id` daripada keyword + indeks sahaja. Dua carian dengan keyword sama tetapi
   julat harga berbeza berkongsi listing yang sama dan harganya berubah-ubah antara scan. Ini hanya data ujian.

