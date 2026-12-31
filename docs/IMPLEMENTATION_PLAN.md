# Implementation Plan — MP Scanner

Mengikut blueprint seksyen 13 dan 16: satu fasa disiapkan dan diuji sebelum fasa seterusnya.

| Fasa | Status |
|------|--------|
| Phase 1 — Core Engine | **Siap** (diluluskan pemilik) |
| Phase 2 — Web Dashboard | **Siap** (diluluskan pemilik) |
| Phase 3 — Android App | **Siap** (diluluskan pemilik) |
| Phase 4 — Automated Marketplace Connectors | **Siap** (diluluskan pemilik; Facebook disahkan terhadap laman sebenar, connector lain belum) |
| Phase 5 — Intelligence | **Siap** (diluluskan pemilik) |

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
3. **Browser worker** — kod routing dan `--queue browser` sedia; service `worker-browser` (Playwright + Chromium) ditambah dalam Phase 4 (runtime dalam `backend/connectors/base/browser.py`).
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
   *(Phase 3: endpoint `POST /notifications/{id}/read` dan `/read-all` ditambah untuk Notification Center
   Android; web belum menggunakannya.)*
   Notifikasi pelayar (Web Push) belum dibina.
3. **Imej web dan Nginx belum dibina dengan Docker** (tiada daemon). Konfigurasi Nginx diuji dengan Nginx 1.24
   tempatan terhadap build production dan API sebenar; ujian e2e lulus melaluinya.
4. **HTTPS** — Nginx mendengar pada HTTP (`WEB_PORT`, lalai 8080). TLS (cth. Certbot) termasuk dalam
   kerja deployment production (blueprint 15). Tetapkan `MPS_AUTH_COOKIE_SECURE=true` apabila HTTPS aktif.
5. **Mock connector** menjana `item_id` daripada keyword + indeks sahaja. Dua carian dengan keyword sama tetapi
   julat harga berbeza berkongsi listing yang sama dan harganya berubah-ubah antara scan. Ini hanya data ujian.

## Phase 3 — Android App

| Item blueprint | Status | Lokasi |
|----------------|--------|--------|
| Expo setup | ✅ | `apps/android/` (Expo SDK 58, expo-router, `app.config.ts`, Metro/Babel/Jest config); React tunggal 19.3.0 dalam monorepo (`overrides`) |
| Authentication | ✅ | `apps/android/app/login.tsx`, `hooks/useSession.tsx`, `services/api.ts` (Bearer token dalam SecureStore) |
| Dashboard | ✅ | `apps/android/app/(app)/(tabs)/index.tsx` (Home) |
| Search Manager | ✅ | `app/(app)/scans/new.tsx`, `scans/[id]/edit.tsx`, `features/searches/SearchForm.tsx` (borang 11.4; logik dikongsi dengan web) |
| My Scans | ✅ | `app/(app)/(tabs)/scans.tsx`, `scans/[id]/index.tsx` (Start / Pause / Resume, sejarah run, padanan, padam) |
| Listing Discovery | ✅ | `app/(app)/(tabs)/discover.tsx` (penapis carian, susunan newest / deal score, infinite scroll), `listings/[id].tsx` |
| Watchlist | ✅ | `app/(app)/watchlist.tsx`, `features/listings/WatchButton.tsx` |
| Push notification | ✅ | Backend: `backend/modules/notifications/{push,delivery}.py`, `push_loop` dalam scheduler, `POST/GET/DELETE /devices`, migration `0003`. Android: `services/push.ts`, `hooks/usePush.ts` |
| Deep linking | ✅ | Scheme `mpscanner://` (`app.config.ts`), `services/deepLinks.ts`, navigasi apabila notifikasi diketik |

Navigasi Android (11.2): Home, Discover, My Scans, Alerts (Notification Center, dengan lencana belum dibaca),
Settings.

**Hasil yang disahkan:** pengguna boleh log masuk, mengurus carian (cipta, edit, mula, jeda, sambung, padam),
melihat padanan dan watchlist, membaca alert (tanda dibaca), dan menerima push. Aliran push diuji hujung ke
hujung dengan proses sebenar (API, scheduler, worker) dan pelayan FCM tiruan tempatan: scan baharu →
notifikasi → mesej FCM HTTP v1 dengan token OAuth, deep link dan channel `alerts` → status `sent`.

Ujian:

- Backend: 86 ujian pytest (baharu: `tests/unit/test_push_sender.py`, `tests/integration/test_push.py` —
  pendaftaran peranti, tanda dibaca, penghantaran, retry/had, token tidak sah dipadam, notifikasi lama
  dilangkau, pass serentak tidak menghantar dua kali, push loop scheduler).
- Android (jest-expo): 36 ujian dalam `apps/android/tests/` — deep link, header Bearer dan 401, log masuk,
  pendaftaran / nyahdaftar push, komponen.
- `expo export --platform android` menghasilkan bundle Hermes tanpa ralat.
- Semakan visual dan aliran interaktif (Playwright, viewport Pixel 7) terhadap pratonton web aplikasi dan
  backend sebenar: log masuk, cipta / edit / mula / jeda scan, ketik alert, watch, tanda semua dibaca,
  log keluar.
- Web: Vitest dan Playwright e2e masih lulus selepas logik dikongsi dipindah ke `packages/api-client`.

### Isu yang belum selesai / untuk fasa seterusnya (Phase 3)

1. **FCM sebenar belum diuji.** Aplikasi telah dipasang pada telefon Android sebenar (APK EAS
   `preview`): log masuk berjaya dan skrin Home memuatkan data dari pelayan VPS. Pembetulan yang
   diperlukan: middleware `onResponse` tidak lagi memulangkan `response` (polyfill `Response` React
   Native gagal semakan `instanceof` openapi-fetch, jadi log masuk yang berjaya dipaparkan sebagai
   "Cannot reach") — PR #5. Push belum diuji kerana tiada projek Firebase. Untuk menguji push: cipta projek Firebase, tambah aplikasi Android `com.mpscanner.app`,
   letak `google-services.json` dalam `apps/android/`, letak akaun servis dalam `secrets/`, kemudian bina
   dengan `npx expo run:android` atau EAS Build (lihat README).
2. **Push memerlukan development build**, bukan Expo Go (token FCM asli).
3. **Ikon dan splash aplikasi** menggunakan lalai Expo; aset jenama belum disediakan.
4. **Web belum menggunakan endpoint tanda dibaca** — kiraan "Unread" di Overview web masih tidak berkurang
   apabila dibaca di web (berkurang apabila dibaca di Android).
5. **Notifikasi `pending` lama** — apabila push mula diaktifkan, notifikasi `pending` yang berumur kurang
   daripada `MPS_PUSH_MAX_AGE_SECONDS` (1 jam) akan dihantar; yang lebih lama ditanda `skipped`.
6. **APK ujian (EAS Build):** profil `preview` dalam `apps/android/eas.json` membina APK. Atas
   permintaan pemilik, profil ini membenarkan pelayan `http://` (`ANDROID_ALLOW_HTTP=true` →
   `usesCleartextTraffic`) sebagai pengecualian khusus untuk ujian; build lain menyekatnya.
   Langkah dalam README. APK telah dibina dan dipasang pada telefon. Build pertama gagal kerana
   `react-native-worklets` 0.15 (peer `expo-router`) tidak serasi dengan `expo-modules-core` 58;
   worklets, reanimated dan gesture-handler kini disemat pada versi Expo SDK 58 (PR #4). ID projek EAS
   disimpan dalam `eas.json`.

## Phase 4 — Automated Marketplace Connectors

Urutan blueprint: Facebook Marketplace, Carousell, Mudah.my, Shopee, Lazada. Pemilik memilih:
bina tanpa pengesahan laman sebenar (container tiada akses), Facebook menggunakan sesi akaun
pemilik sendiri, kesemua lima dibina sekaligus.

| Keperluan blueprint | Facebook | Carousell | Mudah | Shopee | Lazada |
|---------------------|----------|-----------|-------|--------|--------|
| Search flow | Playwright, scroll + GraphQL | `/search/{q}` | `/{region}/for-sale` | API `search_items` | `/catalog/?ajax=true` |
| Listing parser | JSON terbenam + `/api/graphql/` | `initialState` / JSON / pautan | `__NEXT_DATA__` / JSON / JSON-LD / pautan | JSON | JSON `mods.listItems` |
| Normalized output | ✅ | ✅ | ✅ | ✅ | ✅ |
| Pagination | scroll (`max_scrolls`) | — (1 halaman) | `o={page}` | `newest` offset | `page` |
| Penapis lokasi | slug bandar + radius | — | region | `locations` | — |
| Penapis harga | `minPrice` / `maxPrice` | `price_start` / `price_end` | boleh dikonfigurasi (lalai tiada) | `price_min` / `price_max` | `price=min-max` |
| Error handling | `SessionRequired`, `Blocked` (checkpoint) | status + challenge | status + challenge | kod `error` → `Blocked` | halaman punish → `Blocked` |
| Retry policy | 2 cubaan | 3 + retry segera | 3 + retry segera | 2 + retry segera | 2 + retry segera |
| Integration tests | browser sebenar vs pelayan tiruan; worker browser hujung-ke-hujung | respx | respx; scan hujung-ke-hujung; sekatan | respx | respx |
| Health check | carian sebenar; tanpa sesi → `session_required` | carian sebenar | carian sebenar | carian sebenar | carian sebenar |

Infrastruktur: `connectors/base/{http,http_connector,extract,browser}.py`, `connectors/sessions.py`,
ralat `Blocked` / `SessionRequired`, `requires_session`, worker menanda connector `down`,
API sesi dan config (`/connectors/{id}/session`, `PATCH /connectors/{id}` `config`), panel
Session dan editor config di halaman Connectors web, `worker-browser` dalam Docker Compose.

**Hasil:** connector boleh digunakan oleh scheduler dan worker melalui interface standard —
disahkan dengan scan hujung-ke-hujung (Mudah melalui queue `http`; Facebook melalui queue
`browser` dengan Chromium sebenar dan pelayan marketplace tiruan tempatan).

Ujian: backend 144 pytest (baharu: `tests/unit/test_connector_base.py`,
`connectors/*/tests/`, `tests/integration/test_connectors_phase4.py`); web Vitest
`tests/unit/ConnectorCard.test.tsx`.

### Isu yang belum selesai (Phase 4)

1. **Carousell, Mudah, Shopee dan Lazada belum disahkan terhadap laman sebenar.** Parser dan URL
   berdasarkan pengetahuan umum dan fixture sintetik. **Facebook Marketplace disahkan** pada deploy
   VPS pemilik (Docker Compose, `worker-browser`): 10 scan berjadual selesai tanpa ralat, contoh
   satu run 100 listing dijumpai, 58 sepadan, 0 tidak sah; 225 listing Facebook dalam pangkalan
   data. Langkah pengesahan: aktifkan connector, jalankan Health check dan Test di
   halaman Connectors; jika `degraded`, laraskan config atau kongsi HTML / JSON sebenar (tanpa
   data peribadi) untuk pembetulan parser.
2. **Shopee dan Lazada** lazimnya menyekat permintaan automatik tanpa pengesahan pelayar; dijangka
   kerap `blocked`. Tiada pintasan akan dibina.
3. **Imej Docker `worker-browser`** dibina dan berjalan pada VPS pemilik. Build pertama gagal kerana
   Chromium memerlukan `libatomic1`, yang tidak dipasang oleh `playwright install --with-deps` pada
   imej asas Debian semasa; Dockerfile kini memasangnya.
4. **Facebook**: sesi perlu diperbaharui secara manual apabila tamat; risiko sekatan akaun.
5. **Mudah**: nama parameter harga belum diketahui, jadi tidak dihantar (matcher tetap menapis).

## Phase 5 — Intelligence

Pilihan pemilik: cadangan keyword melalui Claude API (tersembunyi tanpa kunci; pengguna memilih
cadangan), Telegram dengan bot token dalam `.env` + chat ID dalam Settings (butang "Send test",
tiada webhook), semua UI pada web dan Android, Smart Deal Score membanding harga dengan median
pasaran carian yang sama (fallback kepada kaedah asal; pemberat 8.2 dan jumlah 100 tidak berubah).

| Ciri blueprint | Backend | Web | Android |
|----------------|---------|-----|---------|
| Price history chart | `price_history` sedia ada | Carta SVG + tooltip + papan kekunci + jadual | Carta View + sentuh + aksesibiliti + jadual |
| Price drop alerts | Watchlist `price_drop` (selain amaran carian sedia ada) | Inbox / push / Telegram sedia ada | Sama |
| Smart Deal Score | `market.py`, `score_details` | Asas skor pada detail listing dan banding | Sama |
| Advanced keyword matching | `"frasa"`, `prefix*`, `~kabur` | Petunjuk sintaks dalam borang | Sama |
| Search templates | `/templates`, `/searches/{id}/template` | Simpan dari carian, guna dalam New Scan, padam dalam Settings | Sama |
| Telegram integration | `telegram.py`, `telegram_loop`, `/settings/telegram` | Settings: chat ID, aktif, Send test | Sama |
| Optional AI keyword expansion | `modules/ai/keywords.py`, `/searches/keyword-suggestions` | Butang "Suggest keywords" + cip pilihan | Sama |
| Listing comparison | `/listings/compare` (2–4) | Pilih pada kad → bar → `/compare` | Pilih pada kad → bar → skrin Compare |

Pengesahan: backend 185 pytest (baharu `tests/unit/test_intelligence.py`,
`tests/integration/test_intelligence.py`); api-client Vitest `insights.test.ts`; web Vitest
`tests/unit/Phase5.test.tsx` dan Playwright e2e "Phase 5" (carta, banding, templat) — 5/5 lulus;
Android jest `tests/phase5.test.tsx` (39 lulus). Skor pasaran disahkan pada data dev sebenar
(scan mock: `price_basis = market`, 50 sampel). Telegram disahkan hujung-ke-hujung terhadap pelayan
Bot API tiruan tempatan (mesej ujian + 50 amaran dihantar oleh scheduler).

### Isu yang belum selesai (Phase 5)

1. **Telegram dan Claude API belum diuji terhadap perkhidmatan sebenar** — rangkaian persekitaran ini
   tidak membenarkan `api.telegram.org` / `api.anthropic.com`. Langkah: tetapkan
   `MPS_TELEGRAM_BOT_TOKEN`, simpan chat ID, tekan "Send test"; tetapkan `MPS_ANTHROPIC_API_KEY` dan
   cuba "Suggest keywords".
2. **Claude Opus 5.6** (model lalai) memerlukan organisasi Anthropic dengan pengekalan data 30 hari;
   di bawah zero data retention, tetapkan `MPS_ANTHROPIC_MODEL=claude-opus-5-5`.
3. **Had kadar Telegram**: Telegram menghadkan kira-kira 1 mesej/saat bagi setiap chat. Banyak
   listing baharu serentak dihantar sebagai mesej berasingan; 429 dicuba semula, tetapi tiada
   ringkasan berkelompok (di luar blueprint).
4. **Median pasaran** termasuk listing yang sedang dinilai dan dikira sekali bagi setiap job scan.
5. **Android**: pratonton web Expo mengikut pautan kad apabila butang Compare/Watch ditekan
   (tingkah laku react-native-web); pada peranti Android butang dalam kad berfungsi berasingan.
   Pilihan perbandingan Android disimpan dalam memori sahaja.

## Selepas Phase 5: beberapa kawasan carian dan Anywhere seluruh negara

Permintaan pemilik (29 Dis 2026): carian "Anywhere" hanya memberi hasil Kuala Lumpur, carian
Pahang tidak memberi hasil, dan carian perlu boleh memilih beberapa lokasi.

| Perubahan | Backend | Web / Android |
|-----------|---------|---------------|
| Beberapa kawasan | `locations` dalam API (maksimum 20; `location` lama masih diterima), migration `0005` | Pilih beberapa negeri (cip) + satu radius dikongsi; "Anywhere" = tiada negeri |
| Padanan lokasi | Lulus jika dalam mana-mana kawasan; nama bandar utama setiap negeri (`places.py`) | Detail carian: "Pahang, Pulau Pinang · 60 km" / "Anywhere in Malaysia" |
| Facebook Anywhere | `anywhere_locations` (KL, Kuching, Kota Kinabalu) pada radius 500 km | — |
| Carian setiap kawasan | Connector dengan penapis lokasi mencari setiap kawasan; `max_results` bagi setiap kawasan | — |

Pengesahan: backend 202 pytest (baharu `tests/unit/test_locations.py`,
`tests/integration/test_locations.py`, ujian Facebook pelbagai kawasan dengan pelayar sebenar);
migration 0005 diuji naik/turun pada data lama; api-client Vitest; scan dev dua negeri memberi
listing daripada kedua-dua negeri.

Belum disahkan: punca sebenar carian Pahang tanpa hasil di VPS (slug `kuantan` atau teks lokasi
listing). Lajur `listings.location_json` di VPS menunjukkan teks lokasi yang diterima.

## Selepas Phase 5: beberapa sesi cookie bergilir

Permintaan pemilik (30 Dis 2026): simpan beberapa sesi cookie bagi satu connector, guna secara
bergilir ("scan pertama guna kuki A, scan kedua guna kuki B"), dan had bilangan sesi ditetapkan di
Settings. Ini pengecualian yang diluluskan pemilik kepada dasar "tiada bypass" (lihat
`docs/CONNECTORS.md`).

| Perubahan | Backend | Web |
|-----------|---------|-----|
| Beberapa sesi | `connector_sessions` berbilang baris (`label`, `status`, `last_used_at`, `use_count`, `last_error`), migration `0006`; API `/connectors/{id}/sessions` (GET, POST, PATCH, DELETE) menggantikan `/session` | Panel Sessions: senarai, status, bilangan scan, tambah / tukar nama / ganti cookie / padam |
| Giliran | `pick_session`: sesi aktif paling lama tidak digunakan; health check dan Test tidak mengubah giliran | — |
| Kegagalan | Sesi `blocked` / `session_required` / `expired` / `unreadable` dilangkau; tiada cubaan semula dengan akaun lain; connector `degraded` jika masih ada sesi aktif, `down` jika tiada | Sebab kegagalan dan nama sesi dipaparkan pada kad connector |
| Had | `app_settings.connector_session_limit` (lalai 5, 1–20); 409 apabila penuh | Settings → Connector sessions |

Pengesahan: backend pytest (baharu `tests/integration/test_connector_sessions.py`, termasuk tiga
scan Facebook bergilir dengan pelayar sebenar terhadap pelayan Facebook palsu); migration 0006
diuji naik/turun pada data lama dan `alembic check`; Vitest web; panel dan tetapan disemak dalam
stack dev.

Belum disahkan: giliran dengan akaun Facebook sebenar di VPS. Android tidak berubah (urus sesi di
web sahaja).

## Selepas Phase 5: notifikasi ralat connector tidak berulang

Permintaan pemilik (31 Dis 2026): tanpa kuki Facebook yang sah, setiap scan yang gagal mencipta
notifikasi `connector_error` (kira-kira satu setiap minit dengan 5 carian), termasuk ke Telegram.

- Satu notifikasi bagi setiap pengguna, connector dan punca (jenis ralat) sehingga scan connector itu
  berjaya semula; merentas semua carian. Punca berbeza dinotifikasi semula.
- Sesi cookie yang ditolak (`Blocked` / `SessionRequired`) dinotifikasi sekali dengan nama sesinya.
- Kegagalan tetap direkod dalam `scan_errors` dan Scan History. Tiada migration (kunci `event_key`
  sedia ada).

Pengesahan: `test_connector_error_is_notified_once_per_cause_until_a_scan_succeeds`,
`test_scans_without_an_active_session_are_notified_once`, dan semakan dalam ujian giliran sesi.
