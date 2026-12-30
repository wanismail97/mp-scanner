# Database — MP Scanner

PostgreSQL 16. Skema diurus oleh Alembic (`backend/migrations/`). Model ORM: `backend/core/models.py`.

```bash
cd backend
MPS_DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/db uv run alembic upgrade head
```

Migration: lihat jadual di bawah (`0001`–`0006`).

## Migration

| Revision | Kandungan |
|----------|-----------|
| `0001` | Skema awal (Phase 1) |
| `0002` | Authentication pengguna (Phase 2) |
| `0003` | Penghantaran push: `notifications.delivery_attempts`, index `ix_notifications_pending` (Phase 3) |
| `0004` | Intelligence: jadual `search_templates`, `listing_matches.score_details`, `notifications.telegram_status` / `telegram_attempts` + index `ix_notifications_telegram_pending`, `users.telegram_chat_id` / `telegram_enabled` (Phase 5) |
| `0005` | Beberapa kawasan carian: `search_profiles.locations_json` (JSONB senarai, lalai `[]`) menggantikan `location_json`; data lama dipindah sebagai senarai satu kawasan. `criteria` templat ditukar daripada `location` kepada `locations`. Downgrade mengekalkan kawasan pertama |
| `0006` | Beberapa sesi cookie per connector: `connector_sessions` tambah `label`, `status`, `last_used_at`, `use_count`, `last_error`; sesi sedia ada dinamakan "Session 1". Jadual baharu `app_settings`. Downgrade memadam `app_settings` dan menyimpan hanya sesi terbaru bagi setiap connector |

## Jadual (blueprint 7.1)

| Jadual | Medan utama | Nota |
|--------|-------------|------|
| `users` | `id`, `email` (unik), `display_name`, `password_hash`, `is_active`, `last_login_at` | Dicipta melalui CLI; `password_hash` argon2id (Phase 2) |
| `devices` | `user_id`, `platform` (`android`), `push_token` (unik), `name`, `last_seen_at`, `created_at` | Peranti push FCM (Phase 3); baris dipadam apabila FCM melaporkan token tidak sah |
| `marketplaces` | `id` (slug), `name`, `enabled`, `base_url` | Diisi daripada connector registry |
| `connectors` | `id`, `marketplace_id`, `execution_strategy`, `capabilities` (JSONB), `concurrency`, `timeout_seconds`, `max_attempts`, `config` (JSONB), `health_status`, `health_details`, `last_health_check_at` | Metadata disegerak daripada kod; tetapan operasi dikekalkan |
| `search_profiles` | `user_id`, `name`, `price_min`, `price_max`, `currency`, `locations_json` (senarai kawasan; `[]` = seluruh Malaysia), `condition_json`, `notification_json`, `status` | Medan 7.3 |
| `search_keywords` | `search_profile_id`, `keyword`, `kind` (`required` / `alternative` / `excluded`), `position` | Keyword wajib, alternatif, dikecualikan (8.1) |
| `search_marketplaces` | `search_profile_id`, `marketplace_id` | Unik per pasangan |
| `scan_schedules` | `search_profile_id`, `interval_seconds`, `duration_seconds` (NULL = sehingga dihentikan), `starts_at`, `ends_at`, `next_run_at`, `last_run_at`, `status` | Partial index `ix_scan_schedules_due` pada `next_run_at WHERE status='active'` |
| `scan_runs` | `scan_schedule_id`, `search_profile_id`, `slot_at`, `idempotency_key` (unik), `status`, `listings_found`, `new_matches`, `queued_at`, `started_at`, `finished_at`, `error` | Sejarah scan |
| `scan_run_connectors` | `scan_run_id`, `connector_id`, `status`, `attempt`, `enqueued_at`, `started_at`, `deadline_at`, `finished_at`, `listings_found`, `new_matches`, `error` | Unit kerja worker; unik per (run, connector) |
| `listings` | `marketplace_id`, `external_listing_id`, `title`, `description`, `price`, `currency`, `condition`, `location_json`, `canonical_url`, `seller_json`, `fingerprint`, `content_hash`, `source_created_at`, `first_seen_at`, `last_seen_at`, `raw_metadata` | Medan 7.4 |
| `listing_images` | `listing_id`, `url`, `position`, `width`, `height` | Unik per (listing, url) |
| `listing_prices` | `listing_id`, `price`, `currency`, `observed_at`, `scan_run_id` | Hanya apabila harga berubah (7.5) |
| `listing_matches` | `listing_id`, `search_profile_id`, `scan_run_id`, `deal_score`, `score_breakdown`, `last_price`, `last_content_hash`, `first_matched_at`, `last_matched_at` | Unik per (listing, profil) |
| `notifications` | `user_id`, `search_profile_id`, `listing_id`, `scan_run_id`, `event_type`, `event_key` (unik), `title`, `body`, `payload`, `status` (`pending` / `sent` / `skipped` / `failed`), `delivery_attempts`, `created_at`, `sent_at`, `read_at` | Inbox + dedup (9.3); partial index `ix_notifications_pending` pada `created_at WHERE status='pending'` untuk penghantaran push |
| `watchlists` | `user_id`, `listing_id`, `note` | Unik per (user, listing) |
| `connector_sessions` | `connector_id`, `label`, `status`, `session_metadata`, `expires_at`, `last_used_at`, `use_count`, `last_error` | Sesi log masuk connector (Phase 4). Beberapa baris (akaun) per connector, had dalam `app_settings`; scan menggunakan sesi `active` secara bergilir (`last_used_at` paling lama dahulu). `session_metadata = {"v": 1, "ciphertext", "cookie_names", "cookie_count"}` — cookie disulitkan (Fernet, kunci HKDF daripada `MPS_AUTH_SECRET_KEY`); nilai tidak pernah disimpan dalam teks biasa |
| `app_settings` | `key` (PK), `value` (JSONB), `updated_at` | Tetapan aplikasi tunggal. Kunci: `connector_session_limit` (lalai 5, 1–20) |
| `search_templates` | `user_id`, `name`, `criteria` (JSONB) | Templat carian (Phase 5). `criteria` = medan carian tanpa nama, disahkan seperti `POST /searches`. Unik `(user_id, name)` |
| `scan_errors` | `scan_run_id`, `connector_id`, `attempt`, `error_type`, `message`, `details`, `retryable` | Setiap kegagalan / listing tidak sah |

## Kekangan penting

- `uq_listings_marketplace_external_id` — unik `(marketplace_id, external_listing_id) WHERE external_listing_id IS NOT NULL`.
- Index `canonical_url` dan `fingerprint` untuk fallback deduplication (8.3).
- `scan_runs.idempotency_key` unik — satu run bagi setiap slot jadual.
- `notifications.event_key` unik — satu notifikasi bagi setiap event.
- `listing_matches (listing_id, search_profile_id)` unik — satu listing boleh dipadankan dengan banyak profil tanpa salinan listing.

## Medan tambahan berbanding blueprint dan sebabnya

| Medan | Sebab |
|-------|-------|
| `listings.fingerprint`, `listings.content_hash`, `listings.seller_json` | Fingerprint fallback (7.4/8.3), pengesanan "listing updated" (9.1), medan `seller` model 5.5 |
| `listing_matches.last_price`, `last_content_hash` | Supaya `price_drop`/`listing_updated` dikira per profil walaupun profil lain melihat perubahan dahulu |
| `search_profiles.notification_json` | Medan "Notification preference" (11.4) |
| `scan_run_connectors.attempt`, `deadline_at`, `enqueued_at` | Retry, timeout dan recovery selepas restart (6.5) |
| `connectors.concurrency`, `timeout_seconds`, `max_attempts`, `config` | Concurrency setting per connector, job timeout, retry (6.5) |
| `users.password_hash`, `is_active`, `last_login_at` | Authentication web dan Android (Phase 2). `password_hash` NULL = tidak boleh log masuk |
| `notifications.delivery_attempts`, status `skipped` | Retry push FCM yang gagal sementara (had `MPS_PUSH_MAX_ATTEMPTS`). `skipped` = tiada peranti Android, semua token tidak sah, atau notifikasi lebih lama daripada `MPS_PUSH_MAX_AGE_SECONDS` (Phase 3) |
| `listing_matches.score_details` | Asas komponen harga Smart Deal Score: `price_basis` (`market` / `range`), `market_median`, `market_samples`, `price_vs_market_pct` (Phase 5) |
| `notifications.telegram_status`, `telegram_attempts` | Penghantaran Telegram berasingan daripada push: `NULL` (bot tidak dikonfigurasi ketika event), `pending`, `sent`, `skipped`, `failed` (Phase 5) |
| `users.telegram_chat_id`, `telegram_enabled` | Tetapan Telegram pengguna (Settings). Bot token hanya dalam `.env` (Phase 5) |
