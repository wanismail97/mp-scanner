# API — MP Scanner

Base path: `/api/v1`. Dokumentasi interaktif OpenAPI: `GET /docs` (dijana oleh FastAPI).

## Authentication (Phase 2)

Semua endpoint `/api/v1` memerlukan sesi kecuali `POST /auth/login`. Tanpa sesi yang sah:
`401 {"error": {"code": "unauthorized", ...}}`.

- **Web**: `POST /auth/login` menetapkan cookie `mps_session` (HttpOnly, SameSite=Lax, `Secure`
  apabila `MPS_AUTH_COOKIE_SECURE=true`). Dashboard memanggil API pada origin yang sama
  (Nginx `/api` → service `api`), jadi tiada CORS.
- **Android / klien lain**: hantar `Authorization: Bearer <access_token>` daripada respons login.
- Token: JWT HS256 ditandatangani dengan `MPS_AUTH_SECRET_KEY`, tamat selepas
  `MPS_AUTH_TOKEN_TTL_SECONDS` (lalai 7 hari). Kata laluan disimpan sebagai hash argon2id.
- Had cubaan: selepas `MPS_AUTH_MAX_FAILED_LOGINS` (10) kegagalan bagi email + IP dalam
  `MPS_AUTH_FAILED_LOGIN_WINDOW_SECONDS` (15 minit) → `429 too_many_requests`.
- Tiada pendaftaran awam. Pengguna dicipta dengan CLI (lihat README).

| Method | Endpoint | Fungsi |
|--------|----------|--------|
| POST | `/auth/login` | `{"email", "password"}` → `{"user", "access_token", "token_type": "bearer", "expires_at"}` + cookie |
| POST | `/auth/logout` | 204, padam cookie |
| GET | `/auth/me` | Pengguna semasa (`id`, `email`, `display_name`, `last_login_at`) |

## Konvensyen

- **Request ID**: hantar `X-Request-ID` (≤128 aksara) atau server menjana satu. Ia dipulangkan dalam header respons dan dalam badan ralat.
- **Pagination**: `?page=1&page_size=20` (maksimum 100). Respons:
  ```json
  {"items": [...], "page": 1, "page_size": 20, "total": 42}
  ```
- **Format ralat** (semua ralat):
  ```json
  {"error": {"code": "validation_error", "message": "Request validation failed",
             "details": [...], "request_id": "…"}}
  ```
  Kod: `validation_error` (422), `unauthorized` (401), `not_found` (404), `conflict` (409),
  `too_many_requests` (429), `internal_error` (500).
- Harga dipulangkan sebagai string perpuluhan (cth. `"1200.00"`).

## Endpoint (blueprint seksyen 10)

| Method | Endpoint | Fungsi |
|--------|----------|--------|
| POST | `/searches` | Cipta carian (status `draft`) |
| GET | `/searches` | Senarai carian (`?status=`) |
| GET | `/searches/{id}` | Detail carian |
| PATCH | `/searches/{id}` | Kemaskini carian (medan yang dihantar sahaja) |
| DELETE | `/searches/{id}` | Padam carian (run yang sedang berjalan dihentikan) |
| POST | `/searches/{id}/start` | Mula pemantauan (`starts_at = now`, `ends_at = now + duration`) |
| POST | `/searches/{id}/pause` | Pause serta-merta |
| POST | `/searches/{id}/resume` | Sambung semula |
| GET | `/searches/{id}/runs` | Sejarah scan (dengan status setiap connector) |
| GET | `/listings` | Listing feed — listing yang sepadan, setiap listing sekali (`?search_id=&marketplace=&sort=newest\|deal_score`) |
| GET | `/listings/compare` | Banding 2–4 listing: `?ids=a&ids=b` → `list[ListingDetailOut]` mengikut susunan `ids` (422 jika kurang 2, lebih 4 atau berulang; 404 jika tiada) — Phase 5 |
| GET | `/listings/{id}` | Detail listing + sejarah harga + imej + padanan + `watched` |
| POST | `/listings/{id}/watch` | Tambah ke watchlist (201 baharu, 200 jika sudah ada) |
| DELETE | `/listings/{id}/watch` | Buang dari watchlist (204, idempotent) — Phase 2 |
| GET | `/watchlist` | Watchlist pengguna, terbaru dahulu (`WatchlistItemOut {id, created_at, listing}`) — Phase 2 |
| GET | `/runs` | Sejarah scan merentas semua carian (`?search_id=&status=`), dengan `search_id` dan `search_name` — Phase 2 |
| GET | `/notifications` | Notification inbox (`?event_type=&unread_only=`) |
| POST | `/notifications/{id}/read` | Tanda satu notifikasi dibaca (`read_at` pertama dikekalkan; 404 jika bukan milik pengguna) — Phase 3 |
| POST | `/notifications/read-all` | Tanda semua dibaca → `{"updated": n}` — Phase 3 |
| POST | `/devices` | Daftar peranti Android untuk push (201 baharu, 200 jika token sudah wujud) — Phase 3 |
| GET | `/devices` | Peranti pengguna (`DeviceOut`, tanpa token) — Phase 3 |
| DELETE | `/devices/{id}` | Nyahdaftar peranti (204, idempotent; dipanggil semasa log keluar) — Phase 3 |
| GET | `/templates` | Templat carian pengguna (`TemplateOut {id, name, criteria, created_at, updated_at}`), ikut nama — Phase 5 |
| POST | `/templates` | `{"name", "criteria"}` — `criteria` = medan `POST /searches` tanpa `name`, peraturan sama (201; 409 jika nama sudah wujud) — Phase 5 |
| POST | `/searches/{id}/template` | `{"name"}` — simpan kriteria carian sedia ada sebagai templat (201 / 409) — Phase 5 |
| PATCH | `/templates/{id}` | `{"name"?, "criteria"?}` — Phase 5 |
| DELETE | `/templates/{id}` | 204 — Phase 5 |
| GET | `/features` | Ciri pilihan pelayan: `{"telegram": bool, "keyword_suggestions": bool}` — Phase 5 |
| GET | `/settings/telegram` | `{"available", "enabled", "chat_id"}` — `available` = bot token ditetapkan pada pelayan — Phase 5 |
| PUT | `/settings/telegram` | `{"enabled": bool, "chat_id": "123456" \| "-100…" \| "@channel" \| null}` (422 jika `enabled` tanpa `chat_id`) — Phase 5 |
| GET | `/settings/connector-sessions` | `{"limit", "max_limit"}` — had sesi cookie bagi setiap connector (lalai 5, maksimum 20) |
| PUT | `/settings/connector-sessions` | `{"limit": 1..20}` — menurunkan had tidak memadam sesi sedia ada; hanya menghalang penambahan |
| POST | `/settings/telegram/test` | Hantar mesej ujian → `{"ok": true}` (503 jika tiada bot token; 422 jika tiada chat ID atau Telegram menolak; 502 jika Telegram tidak dapat dihubungi) — Phase 5 |
| POST | `/searches/keyword-suggestions` | Cadangan keyword AI (Claude): `{"name"?, "keywords", "required_keywords", "exclude_keywords"}` → `{"suggestions": [{"keyword", "reason"}]}`. Tiada yang ditambah secara automatik. 503 jika `MPS_ANTHROPIC_API_KEY` tiada; 422 tanpa keyword; 502 jika Claude gagal — Phase 5 |
| GET | `/marketplaces` | Senarai marketplace |
| PATCH | `/marketplaces/{id}` | `{"enabled": bool}` — marketplace dinyahaktif tidak boleh dipilih untuk carian baharu dan dilangkau oleh scheduler — Phase 2 |
| GET | `/connectors` | Senarai connector + metadata (5.4), `requires_session`, `health_details` (termasuk `reason`), `config` (berkesan) dan `config_overrides` |
| PATCH | `/connectors/{id}` | Tetapan operasi: `enabled`, `concurrency` (1–50), `timeout_seconds` (5–3600), `max_attempts` (1–10) — Phase 2; `config` (override JSON, disahkan dengan model config connector; `{}` = lalai) — Phase 4 |
| GET | `/connectors/{id}/sessions` | `{"limit", "active", "items": [...]}` — senarai sesi cookie (akaun) mengikut urutan ditambah. Setiap item: `id`, `label`, `status` (`active` \| `expired` \| `session_required` \| `blocked` \| `unreadable`), `cookie_count`, `cookie_names`, `expires_at`, `last_used_at`, `use_count`, `last_error`, `created_at`, `updated_at` — tiada nilai cookie |
| POST | `/connectors/{id}/sessions` | `{"label"?: "…", "cookies": [...] \| {...} \| "a=b; c=d"}` → 201 + item. Label lalai "Session N". 422 jika connector tanpa `requires_session` / cookie wajib tiada; 409 jika had sesi dicapai |
| PATCH | `/connectors/{id}/sessions/{session_id}` | `{"label"?, "cookies"?}` — tukar nama dan/atau ganti cookie (status kembali `active`, `last_error` dikosongkan) |
| DELETE | `/connectors/{id}/sessions/{session_id}` | Padam satu sesi (204) |
| GET | `/connectors/{id}/health` | Jalankan health check dan simpan status |
| POST | `/connectors/{id}/test` | Dry-run carian connector (tiada data disimpan) |

Setiap item listing (`ListingOut`) dalam feed, detail dan watchlist kini mengandungi `watched`.

## Intelligence (Phase 5)

### Smart Deal Score — `score_details`

Setiap `ListingMatchOut` (dalam `matches` listing) mempunyai `score_details` yang menerangkan
komponen harga (30 mata) Deal Score blueprint 8.2. Pemberat lain tidak berubah; jumlah kekal 100.

```json
{"price_basis": "market", "market_median": "1100.00", "market_samples": 8, "price_vs_market_pct": -12.3}
```

- `market`: harga dibanding median harga listing serupa yang telah dipadankan oleh carian yang
  sama (mata wang sama, dilihat dalam 30 hari, sekurang-kurangnya 5 listing). Harga ≤ 70% median
  = 30 mata; ≥ 130% median = 0; linear di antaranya (median = 15).
- `range`: data pasaran belum cukup — kaedah asal (kedudukan dalam julat harga carian).
  `{"price_basis": "range"}`.
- Penapis harga min/max carian tetap terpakai dahulu.

### Sintaks keyword lanjutan

Boleh digunakan dalam `keywords`, `required_keywords` dan `exclude_keywords` (carian dan templat):

| Sintaks | Maksud |
|---------|--------|
| `iphone 15` | Biasa: semua perkataan wujud (sebarang susunan), seperti sebelum ini |
| `"iphone 15 pro"` | Frasa tepat: perkataan bersebelahan, mengikut susunan |
| `galax*` | Prefix: perkataan yang bermula dengan `galax` |
| `~samsung` | Kabur: membenarkan 1 kesilapan ejaan (perkataan ≥ 4 huruf), 2 untuk ≥ 8 huruf |

Boleh digabung, cth. `"~samsnug galax*"`. Keyword mesti mengandungi sekurang-kurangnya satu huruf
atau digit (422 jika tidak). Simbol sintaks dibuang daripada pertanyaan yang dihantar ke marketplace
(`"iphone 15" ~pro` → `iphone 15 pro`); padanan sebenar dibuat oleh matching engine.

### Amaran penurunan harga watchlist

Apabila harga listing turun, setiap pengguna yang memerhatikannya (watchlist) menerima
`price_drop` dengan `search_profile_id = null` dan `payload.source = "watchlist"` — kecuali pemilik
carian yang sudah menerima `price_drop` untuk listing itu daripada carian tersebut.

### Telegram

Apabila `MPS_TELEGRAM_BOT_TOKEN` ditetapkan, setiap notifikasi baharu ditanda
`telegram_status = pending`. Scheduler menghantarnya (`sendMessage`) kepada pengguna yang
mengaktifkan Telegram dengan chat ID; selainnya `skipped`. Mesej: tajuk, badan dan URL listing.

## Peranti dan push Android (Phase 3)

`POST /devices`:

```json
{"platform": "android", "push_token": "<token FCM peranti>", "name": "Pixel 7"}
```

- `push_token` ialah token FCM asli daripada `getDevicePushTokenAsync()` (10–4096 aksara).
  Token unik: jika token sama didaftar semula (oleh pengguna sama atau lain), baris sedia ada
  dikemas kini dan dipindah kepada pengguna yang mendaftar, dengan `last_seen_at = now()`.
- Respons `DeviceOut {id, platform, name, last_seen_at, created_at}` — token tidak dipulangkan.

Penghantaran (scheduler, apabila `MPS_FCM_CREDENTIALS_FILE` ditetapkan) membaca notifikasi
`pending` dan menghantar mesej FCM HTTP v1 ke setiap peranti Android pengguna:

```json
{"message": {"token": "…",
  "notification": {"title": "New listing: …", "body": "MYR 104.00 · iPhone 15 Pro · score 85"},
  "data": {"notification_id": "…", "event_type": "new_listing",
           "url": "mpscanner://listings/<listing_id>"},
  "android": {"priority": "high", "notification": {"channel_id": "alerts"}}}}
```

Deep link dalam `data.url`: `mpscanner://listings/{id}` (ada listing), `mpscanner://scans/{search_id}`
(event carian), atau `mpscanner://alerts`. Aplikasi membuka skrin tersebut apabila notifikasi diketik dan
menanda notifikasi dibaca melalui `notification_id`.

Tambahan operasi (di luar `/api/v1`): `GET /healthz` — semakan DB + Valkey untuk Docker health check (tidak memerlukan sesi).

## Cipta carian

`POST /api/v1/searches` — mengikut contoh konfigurasi blueprint 2.2:

```json
{
  "name": "iPhone 15 Pro",
  "keywords": ["iPhone 15 Pro", "15 Pro 256GB"],
  "required_keywords": [],
  "exclude_keywords": ["parts", "broken", "screen only"],
  "price_min": 500,
  "price_max": 1500,
  "currency": "MYR",
  "locations": [
    {"country": "MY", "state": "Kedah", "radius_km": 50},
    {"country": "MY", "state": "Pahang", "radius_km": 50}
  ],
  "condition": ["used", "new"],
  "marketplaces": ["mock"],
  "interval_seconds": 300,
  "duration_seconds": 86400,
  "notifications": ["new_listing", "price_drop"]
}
```

| Medan | Peraturan |
|-------|-----------|
| `keywords` | Keyword alternatif — sekurang-kurangnya satu mesti ada dalam listing |
| `required_keywords` | Keyword wajib — semua mesti ada |
| `exclude_keywords` | Listing ditolak jika mana-mana ada |
| `keywords` / `required_keywords` | Sekurang-kurangnya satu keyword diperlukan |
| `price_min` ≤ `price_max` | Inklusif |
| `locations` | Senarai kawasan carian (maksimum 20; pendua dibuang). Setiap kawasan: `country`, `state`, `city`, `radius_km`, `coordinates {lat, lon}` — semuanya pilihan. `[]` = mana-mana di Malaysia. Listing lulus jika berada dalam **mana-mana** kawasan |
| `location` | Bentuk lama: satu kawasan, dijadikan `locations: [location]`. Jangan hantar bersama `locations` (422). Dalam `PATCH`, `location: null` = kosongkan kawasan. Respons `SearchOut` masih membawa `location` = kawasan pertama (atau `null`) |
| `condition` | `new`, `like_new`, `used`, `refurbished`, `for_parts` |
| `marketplaces` | Mesti wujud dan aktif dalam `/marketplaces` |
| `interval_seconds` | ≥ `MPS_MIN_INTERVAL_SECONDS` (lalai 60). Pratetap UI: 60, 300, 600, 900, 1800, 3600 atau custom |
| `duration_seconds` | `null` = sehingga dihentikan. Pratetap UI: 3600, 21600, 43200, 86400, 259200, 604800 atau custom |
| `notifications` | Jenis event yang dikehendaki; `null` = lalai |

Respons (`SearchOut`) mengandungi semua medan di atas serta `status` dan `schedule`
(`interval_seconds`, `duration_seconds`, `starts_at`, `ends_at`, `next_run_at`, `last_run_at`, `status`).

## Jenis notifikasi

`new_listing`, `price_drop`, `listing_updated`, `search_completed`, `search_expired`,
`connector_error`, `scan_recovery`.
