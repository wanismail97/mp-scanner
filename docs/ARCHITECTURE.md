# Seni Bina — MP Scanner

Dokumen ini menerangkan seni bina yang **telah dibina** setakat Phase 3 (Core Engine, Web Dashboard,
Android App).
Sumber keperluan: [`PRD.md`](PRD.md) (Master Blueprint v1.1).

## 1. Service

| Service       | Arahan                                            | Peranan |
|---------------|---------------------------------------------------|---------|
| `api`         | `uvicorn main:app`                                | REST API `/api/v1`, `/healthz` |
| `scheduler`   | `python -m modules.scheduler.main`                | Cipta scan run mengikut jadual, recovery, expiry; hantar push FCM (Phase 3) |
| `worker-http` | `python -m workers.main --queue http`             | Jalankan connector bukan-browser dan pipeline listing |
| `worker-browser` | `python -m workers.main --queue browser`       | Jalankan connector `browser` (Facebook) dengan Playwright Chromium; imej `infrastructure/docker/browser-worker.Dockerfile`, `shm_size` 1 GB |
| `postgres`    | PostgreSQL 16                                     | Data kekal |
| `valkey`      | Valkey 8 (AOF aktif)                              | Queue, delayed retry, concurrency lease, isyarat batal, had cubaan login |
| `nginx`       | Nginx 1.27 (imej `web.Dockerfile`)                | Hidang web dashboard (SPA statik) dan proxy `/api`, `/healthz` ke `api` |

API, scheduler dan worker ialah proses berasingan yang berkongsi satu codebase (`backend/`).

## 2. Aliran data

```mermaid
flowchart TD
    API[FastAPI] -->|search_profiles, scan_schedules| DB[(PostgreSQL)]
    S[Scheduler] -->|baca jadual aktif ikut jam DB| DB
    S -->|scan_runs + scan_run_connectors| DB
    S -->|ScanJob| R[Worker Router]
    R -->|execution_strategy = browser| QB[mps:queue:browser]
    R -->|lain-lain| QH[mps:queue:http]
    QH --> WH[HTTP Worker]
    QB --> WB[Browser Worker]
    WH --> C[Connector.search]
    WB --> C
    C --> N[Connector.normalize]
    N --> LN[Listing Normalizer]
    LN --> D[Duplicate Detection + Price History]
    D --> M[Matching Engine + Deal Score]
    M --> NT[Notification Engine]
    NT -->|notifications, event_key unik| DB
```

## 3. Scheduler (`backend/modules/scheduler/`)

Setiap tick (lalai 2 saat):

1. **Promote delayed** — job retry yang sudah tiba masanya dipindah dari `mps:delayed` (sorted set) ke queue sasaran (skrip Lua atomik).
2. **Recovery**
   - `scan_run_connectors` berstatus `running` yang melepasi `deadline_at` + grace → worker dianggap mati. Job di-queue semula (event `scan_recovery`) atau ditanda `failed` jika cubaan sudah habis.
   - Status `queued` yang `enqueued_at` terlalu lama (entri queue hilang, cth. Valkey restart) → dihantar semula.
3. **Expiry** — jadual yang `now() >= ends_at` ditanda `expired` dan tidak dijadualkan semula (event `search_expired`).
4. **Slot baharu** — `SELECT … FOR UPDATE SKIP LOCKED` pada jadual aktif yang `next_run_at <= now()`:
   - Slot = slot terkini pada grid `next_run_at + k × interval`. Slot yang terlepas semasa downtime digabung menjadi **satu** catch-up run.
   - `scan_runs.idempotency_key = "{schedule_id}:{slot ISO}"` (unique) → tiada duplicate job bagi slot yang sama.
   - Jika run sebelumnya masih `queued`/`running`, slot dilangkau (tiada pertindihan run bagi carian yang sama).
   - Job dihantar ke Valkey **selepas** transaksi commit.

Semua pengiraan masa menggunakan `now()` PostgreSQL. Jadual disimpan dalam DB, jadi scheduler menyambung sendiri selepas restart.

### Pemetaan lifecycle (blueprint 6.4)

| Blueprint         | Pelaksanaan |
|-------------------|-------------|
| Draft             | `scan_schedules.status = draft` (sebelum `start`) |
| Queued / Running  | `scan_runs.status` |
| Completed / Partial / Failed | `scan_runs.status` (diterbitkan daripada status setiap connector) |
| WaitingNextRun    | `scan_schedules.status = active` tanpa run yang sedang berjalan |
| Paused            | `scan_schedules.status = paused`; run yang sedang berjalan → `paused` |
| Expired           | `scan_schedules.status = expired` |

## 4. Worker (`backend/workers/`)

- **Claim**: baris `scan_run_connectors` dikunci (`FOR UPDATE SKIP LOCKED`) dan ditukar `queued → running`. Entri queue berganda diabaikan → job idempotent.
- **Concurrency per connector**: lease dalam Valkey sorted set (`mps:concurrency:{connector}`) dengan tamat tempoh. Jika penuh, job ditangguh sebentar.
- **Timeout**: `connectors.timeout_seconds` dikenakan pada `search()`.
- **Retry**: ralat `retryable` (cth. `ConnectorUnavailable`, `ConnectorTimeout`, `RateLimited`) dicuba semula dengan exponential backoff (`base × 2^(n-1)`, had maksimum, jitter ±20%) sehingga `connectors.max_attempts`. Setiap kegagalan direkod dalam `scan_errors`. Kegagalan muktamad → event `connector_error`, tetapi tidak setiap scan: satu notifikasi bagi setiap connector dan punca (jenis ralat) sehingga scan connector itu berjaya semula, merentas semua carian pengguna. Punca berbeza dinotifikasi semula. Sesi cookie yang ditolak dinotifikasi sekali (ia tidak digunakan lagi sehingga cookie diganti).
- **Berhenti serta-merta**: `POST /searches/{id}/pause` menanda run `paused` dan menetapkan kunci `mps:cancel:{run}`; worker memantau kunci itu semasa `search()` dan antara listing, lalu membatalkan kerja.
- **Pipeline** (`workers/pipeline.py`): setiap listing diproses dalam transaksi sendiri dengan advisory lock pada identitinya (external ID / URL / fingerprint) supaya worker serentak tidak mencipta listing pendua.

## 5. Pipeline listing

1. `connector.normalize(raw)` → `NormalizedListing` (model blueprint 5.5).
2. `modules/listings/normalizer.py` — bersihkan whitespace, mata wang huruf besar, kosa kata condition, canonical URL (buang `utm_*`, `ref`, `fbclid`, fragment), `fingerprint`, `content_hash`.
3. `modules/listings/dedup.py` — cari listing sedia ada mengikut keutamaan blueprint 8.3: (marketplace, external ID) → canonical URL → fingerprint. Rekod harga baharu dalam `listing_prices` hanya apabila harga berubah.
4. `modules/matching/engine.py` — peraturan 8.1 dan Deal Score 8.2. Sintaks keyword lanjutan
   (`"frasa"`, `prefix*`, `~kabur`) dalam `modules/matching/keywords.py`. Komponen harga dibanding
   median pasaran (`modules/matching/market.py`, dikira sekali setiap job scan) apabila profil
   mempunyai ≥ 5 listing sepadan dalam 30 hari (Smart Deal Score, Phase 5).
5. `listing_matches` (unik per listing + profil). Event:
   - padanan baharu → `new_listing` (sekali sahaja);
   - harga lebih rendah daripada harga terakhir yang dilihat oleh profil ini → `price_drop`;
   - kandungan berubah → `listing_updated`;
   - harga turun → `price_drop` juga kepada setiap pengguna yang memerhatikan listing (watchlist),
     kecuali pemilik profil yang sudah menerimanya (Phase 5).

## 6. Notification engine

`modules/notifications/` menyimpan setiap event ke jadual `notifications` dengan `event_key = sha256(user | profil | listing | jenis | perubahan)` (unik). `INSERT … ON CONFLICT DO NOTHING` menjamin event dihantar sekali. Saluran penghantaran membaca notifikasi `pending`: push Android melalui FCM dibina dalam Phase 3
(seksyen 12); Telegram dalam Phase 5 (seksyen Intelligence); web realtime belum dibina.

Keutamaan notifikasi per carian disimpan dalam `search_profiles.notification_json` (medan "Notification preference" borang 11.4). Lalai: `new_listing`, `price_drop`, `search_expired`, `connector_error`, `scan_recovery`.

## 7. Konfigurasi

Semua konfigurasi melalui environment variable berawalan `MPS_` (lihat `backend/core/config.py` dan `.env.example`).

## 8. Logging

`structlog` dengan output JSON (satu baris per event) yang mengandungi `service`, `request_id` (API), `scan_run_id`, `connector_id` dan sebagainya.

## 9. Authentication (Phase 2)

- `backend/core/security.py`: hash kata laluan argon2id, token JWT HS256 (`sub`, `iat`, `exp`, `jti`).
- `backend/api/dependencies/user.py`: `get_current_user` membaca `Authorization: Bearer` dahulu, kemudian
  cookie `mps_session`. Semua router `/api/v1` kecuali `auth` dilindungi pada peringkat router.
- `backend/api/routes/auth.py`: login (had cubaan dalam Valkey, kunci `mps:login-failures:{email}:{ip}`),
  logout, `me`.
- `backend/core/cli.py`: `create-user` dan `set-password`. Tiada pendaftaran awam.
- Uvicorn dijalankan dengan `--proxy-headers`; Nginx menulis ganti `X-Forwarded-For` dengan alamat klien
  supaya had cubaan login menggunakan IP sebenar. Port API hanya terikat pada `127.0.0.1`.
- Di belakang proksi HTTPS pada hos (domain, cth. Caddy), Nginx mengambil alamat klien daripada
  `X-Forwarded-For` proksi itu (`real_ip`, hanya daripada alamat peribadi) dan menghantar
  `X-Forwarded-Proto: https`. Klien yang terus ke port Nginx tidak boleh memalsukan alamatnya.
- Nginx mencari alamat `api` melalui DNS Docker (`resolver 127.0.0.11`, cache 10 s) pada setiap
  permintaan, bukan sekali semasa mula. Container `api` yang dibina semula mendapat IP baharu; tanpa
  ini Nginx memberi 502 sehingga dimulakan semula. Nginx juga boleh bermula walaupun `api` belum hidup.

## 10. Web dashboard (`apps/web/`, Phase 2)

| Lapisan | Pilihan |
|---------|---------|
| Framework | TanStack Start 1.170 (React 19, TanStack Router file-based) dalam mod SPA |
| Data | TanStack Query; polling `refetchInterval` 10–30 s untuk status scan dan listing |
| Gaya | Tailwind CSS 4; token reka bentuk daripada `packages/ui-tokens` (tema gelap lalai, tema terang pilihan) |
| API | `packages/api-client` (openapi-fetch) dengan jenis daripada `packages/shared-types` (dijana daripada OpenAPI) |
| Ujian | Vitest (unit, jsdom) dan Playwright (e2e terhadap backend sebenar) |
| Lint | Biome |

Semua route dirender di pelayar (`defaultSsr: false`, `spa.enabled`). Build menghasilkan fail statik
(`apps/web/dist/client`, shell `_shell.html`) yang dihidang oleh Nginx; tiada pelayan Node dalam
production. Dashboard dan API berada pada origin yang sama, jadi cookie HttpOnly berfungsi tanpa CORS.

Struktur:

```text
apps/web/
├── app/          router, start (SSR off), styles.css, routeTree.gen.ts (dijana)
├── routes/       __root, login, _app (layout + semakan sesi) dan halaman di bawah _app/
├── components/   UI asas: Button, Card, Field, StatusBadge, Pagination, States, Icon
├── features/     auth, searches (borang New Scan, tindakan jadual), listings, runs, connectors
├── services/     api.ts (query TanStack), theme.ts
└── tests/        unit/ (Vitest) dan e2e/ (Playwright)
packages/
├── shared-types/ openapi.json + api.d.ts (dijana: npm run generate:types)
├── api-client/   createApiClient, unwrap → ApiError, fieldErrors; format, search-form (dikongsi web + Android)
└── ui-tokens/    warna, radius, motion, statusTone; tokens.css dijana daripada index.ts
```

Navigasi mengikut blueprint 11.3: Overview, Search Profiles, Discover, Watchlist, Scan History,
Marketplaces, Connectors, Settings. Borang New Scan mengikut 11.4.

## 11. Aplikasi Android (`apps/android/`, Phase 3)

| Lapisan | Pilihan |
|---------|---------|
| Framework | React Native 0.88 + Expo SDK 58, expo-router (route berasaskan fail) |
| Data | TanStack Query (sama seperti web); `packages/api-client` dengan header `Authorization: Bearer` |
| Sesi | Alamat server + token disimpan dalam `expo-secure-store`; 401 → sesi dibuang dan kembali ke skrin log masuk |
| Gaya | `StyleSheet` React Native dengan token `packages/ui-tokens` (tema gelap lalai, terang / ikut sistem pilihan) |
| Push | `expo-notifications`: kebenaran, channel `alerts`, token FCM asli → `POST /devices` |
| Ujian | jest-expo + React Native Testing Library; `expo export --platform android` mengesahkan bundle |

Logik borang New Scan (`search-form`) dan format (`format`) dikongsi dengan web melalui
`packages/api-client` (subpath `@mp-scanner/api-client/format` dan `/search-form`).

Navigasi (blueprint 11.2): tab Home, Discover, My Scans, Alerts, Settings. Skrin tambahan dalam stack:
New Scan (modal), detail scan, edit scan, detail listing, Watchlist.

```text
apps/android/
├── app/          _layout (provider), login, (app)/_layout (push + deep link), (app)/(tabs)/…,
│                 (app)/scans/new, (app)/scans/[id]/{index,edit}, (app)/listings/[id], (app)/watchlist
├── components/   ui (Text, Card, Button, Chip, Field, Input), StatusBadge, States, Section, Logo
├── features/     listings (ListingCard, WatchButton), searches (SearchForm, KeywordInput, SearchCommandButton)
├── hooks/        useSession, useTheme, queries (TanStack Query), usePush
├── services/     api, storage, push, deepLinks, theme
└── tests/        jest (deep link, auth Bearer, pendaftaran push, komponen)
```

Fail `*.web.ts` (`hooks/usePush.web.ts`, `services/notificationsSetup.web.ts`) hanya untuk pratonton web
yang digunakan bagi semakan visual — push tidak wujud di web.

## 12. Push notification (Phase 3)

```text
worker → notifications (pending) → scheduler push_loop (setiap MPS_PUSH_INTERVAL_SECONDS)
       → FCM HTTP v1 → telefon Android → ketik → deep link mpscanner://… → skrin berkaitan
```

- `modules/notifications/push.py`: `FcmSender` menandatangani JWT akaun servis (RS256), menukarnya kepada
  token OAuth di `token_uri` (dicache sehingga 60 s sebelum tamat), dan menghantar ke
  `{MPS_FCM_ENDPOINT}/v1/projects/{project_id}/messages:send`.
- `modules/notifications/delivery.py`: `deliver_pending` mengambil sehingga `MPS_PUSH_BATCH_SIZE`
  notifikasi `pending` tertua dengan `FOR UPDATE SKIP LOCKED` (dua pass serentak tidak menghantar dua kali).
  - Berjaya pada sekurang-kurangnya satu peranti → `sent` + `sent_at`.
  - Tiada peranti Android, semua token tidak sah, atau lebih lama daripada `MPS_PUSH_MAX_AGE_SECONDS`
    (lalai 1 jam) → `skipped`.
  - Ralat sementara (401, 429, 5xx, rangkaian) → kekal `pending`, `delivery_attempts + 1`; selepas
    `MPS_PUSH_MAX_ATTEMPTS` → `failed`.
  - `404` / `UNREGISTERED` / `SENDER_ID_MISMATCH` → baris `devices` dipadam.
- Push hanya aktif apabila `MPS_FCM_CREDENTIALS_FILE` ditetapkan (log `scheduler_started` memaparkan
  `push_enabled`). Tanpanya, notifikasi kekal dalam inbox aplikasi dan web.

## Connector marketplace (Phase 4)

- Connector HTTP (Carousell, Mudah, Shopee, Lazada) menggunakan `HttpFetcher` (httpx) dengan had
  kadar per connector, retry segera untuk ralat rangkaian / 5xx, dan pemetaan status kepada ralat
  connector. Connector browser (Facebook) membuka Chromium dengan cookie sesi pemilik.
- Sebelum menjalankan connector `requires_session`, worker mengambil sesi aktif seterusnya secara
  bergilir daripada `connector_sessions` (paling lama tidak digunakan dahulu) dan menyahsulitnya;
  tiada sesi aktif → `SessionRequired`.
- `Blocked` dan `SessionRequired` tidak diulang, termasuk dengan akaun lain. Worker menanda sesi
  yang gagal, menanda connector `degraded` (masih ada sesi aktif) atau `down` (tiada), dengan
  `health_details.reason`, dan notifikasi `connector_error` dicipta mengikut peraturan sekali-bagi-setiap-punca di atas.
- Tiada pintasan anti-bot (CAPTCHA, stealth, proxy). Lihat `docs/CONNECTORS.md`.

## Lokasi carian

Carian menyimpan senarai kawasan (`search_profiles.locations_json`); `[]` = seluruh Malaysia.
Rule `location` (`modules/matching/engine.py`) meluluskan listing yang berada dalam **mana-mana**
kawasan dan mengambil skor kawasan terbaik:

- Koordinat listing dan kawasan ada → jarak haversine ≤ `radius_km`.
- Jika tidak → padanan teks lokasi listing dengan bandar / negeri kawasan, serta nama lain dan
  bandar utama negeri itu (`modules/matching/places.py`, contoh Pahang → Kuantan, Temerloh,
  Bentong; Pulau Pinang → Penang, George Town). Ini perlu kerana marketplace seperti Facebook
  sering memaparkan nama bandar sahaja. Nama yang wujud di lebih daripada satu negeri (contoh
  Pekan, Ampang) tidak dimasukkan.
- Lokasi listing tidak diketahui → lulus dengan sepertiga pemberat.

Connector dengan penapis lokasi mencari setiap kawasan berasingan (`docs/CONNECTORS.md`).

## Intelligence (Phase 5)

| Ciri | Lokasi |
|------|--------|
| Carta sejarah harga | Geometri dikongsi `packages/api-client/src/insights.ts`; web SVG `apps/web/features/listings/PriceChart.tsx`; Android View `apps/android/features/listings/PriceChart.tsx`. Garis langkah (harga kekal sehingga berubah), crosshair/tooltip, papan kekunci, paparan jadual |
| Amaran penurunan harga | `workers/pipeline.py` (`_watchlist_price_drops`) |
| Smart Deal Score | `modules/matching/market.py`, `engine.py` (`market_comparison`), `listing_matches.score_details` |
| Keyword lanjutan | `modules/matching/keywords.py`; pertanyaan marketplace menggunakan `search_text()` |
| Templat carian | `api/routes/templates.py`; web New Scan / Search detail / Settings; Android sama |
| Telegram | `modules/notifications/telegram.py`; `telegram_loop` dalam scheduler (selang `MPS_TELEGRAM_INTERVAL_SECONDS`, kelompok `MPS_TELEGRAM_BATCH_SIZE`, `FOR UPDATE SKIP LOCKED`). 429/5xx/rangkaian = cuba semula sehingga `MPS_TELEGRAM_MAX_ATTEMPTS`; 4xx lain = `failed`; lebih lama daripada `MPS_TELEGRAM_MAX_AGE_SECONDS` = `skipped` |
| Cadangan keyword AI | `modules/ai/keywords.py` — Claude API (`anthropic` SDK), output JSON berstruktur, `fallbacks: "default"` (beta server-side fallback). Cadangan dibersihkan (buang pendua, keyword sedia ada / dikecualikan) dan hanya dipaparkan; pengguna memilih |
| Perbandingan listing | `GET /listings/compare`; web `/compare` (pilihan disimpan dalam `sessionStorage`); Android skrin `compare` (memori) |
| Ciri pilihan | `GET /features` — UI menyembunyikan cadangan AI jika tiada kunci |
