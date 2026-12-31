# MP Scanner

Personal marketplace scanner: memantau marketplace mengikut profil carian, mengumpul listing
yang sepadan ke satu dashboard dan menghasilkan notifikasi.

Status: **Phase 1 — Core Engine**, **Phase 2 — Web Dashboard**, **Phase 3 — Android App** dan
**Phase 4 — Automated Marketplace Connectors** siap. Lihat [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md).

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
├── modules/        searches, scheduler, listings, matching, notifications, ai
├── connectors/     base interface, registry, mock
├── workers/        worker engine, router, pipeline, backoff, concurrency
├── migrations/     Alembic
├── tests/          unit + integration
└── main.py         FastAPI app
apps/web/           Web dashboard (TanStack Start, React, Tailwind CSS)
apps/android/       Aplikasi Android (React Native + Expo, expo-router)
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

Service: `postgres`, `valkey`, `migrate` (sekali jalan), `api`, `scheduler`, `worker-http`,
`worker-browser` (Playwright + Chromium, untuk Facebook Marketplace), `nginx` (dashboard + proxy `/api`).

### Domain dan HTTPS

Untuk menggunakan domain (cth. `mps.contoh.com`), letakkan proksi HTTPS pada hos di hadapan
`nginx`. Contohnya [Caddy](https://caddyserver.com), yang mendapatkan sijil Let's Encrypt secara
automatik:

1. DNS: rekod `A` untuk nama domain → IP VPS. Port 80 dan 443 mesti terbuka.
2. `/etc/caddy/Caddyfile`:
   ```
   mps.contoh.com {
       reverse_proxy 127.0.0.1:8080
   }
   ```
3. `.env`: `WEB_PORT=127.0.0.1:8080` (port HTTP tidak lagi terbuka ke luar) dan
   `MPS_AUTH_COOKIE_SECURE=true`, kemudian `docker compose up -d`.

`nginx` mempercayai `X-Forwarded-For` daripada alamat peribadi (proksi pada hos), supaya had cubaan
log masuk kekal bagi setiap pelanggan. Proksi mesti menggantikan header itu, bukan menambah pada
header daripada pelanggan (Caddy berbuat begitu secara lalai). Aplikasi Android: taip
`https://mps.contoh.com` pada skrin log masuk.

### Marketplace connectors (Phase 4)

Connector: Facebook Marketplace, Carousell, Mudah.my, Shopee, Lazada (lihat
[`docs/CONNECTORS.md`](docs/CONNECTORS.md)). Semuanya **dinyahaktif secara lalai**: aktifkan di
halaman **Marketplaces** dan **Connectors**, kemudian jalankan **Health check**.

> ⚠️ Hanya Facebook Marketplace telah disahkan terhadap laman sebenar. Jika health menunjukkan `degraded`
> (`no_listings_parsed`), struktur laman mungkin berbeza — URL dan parameter boleh dibetulkan
> dalam **Connectors → Settings → Connector config**.

Facebook memerlukan sesi akaun anda sendiri: log masuk ke facebook.com dalam pelayar, eksport
cookie (contoh: sambungan Cookie-Editor → Export → JSON), kemudian tampal di **Connectors →
Facebook Marketplace → Sessions → Add session**. Cookie `c_user` dan `xs` wajib; ia disimpan
tersulit. Anda boleh menambah beberapa akaun (had di **Settings → Connector sessions**, lalai 5);
setiap scan menggunakan akaun seterusnya secara bergilir. Sesi yang tamat atau disekat dilangkau
sehingga cookie baharu ditampal (**Replace cookies**); connector ditanda `down` hanya apabila tiada
sesi aktif lagi. Automasi akaun peribadi melanggar terma Meta dan akaun mungkin disekat.

Connector tidak memintas sekatan anti-bot (CAPTCHA, challenge). Jika disekat, ia berhenti dan
melaporkan `blocked`.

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
# browser worker (Facebook): perlukan Playwright + Chromium
uv sync --extra browser && uv run playwright install chromium
uv run python -m workers.main --queue browser
```

Jika Chromium sudah dipasang di tempat lain, tetapkan `MPS_BROWSER_EXECUTABLE_PATH`.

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

### Aplikasi Android

Aplikasi berada dalam `apps/android` (Expo SDK 58). Push memerlukan *development build* (bukan Expo Go).

```bash
npm install                                  # dari root repo
npm run dev:android                          # Metro bundler (expo start)
npm run android -w @mp-scanner/android       # bina dan pasang pada emulator/telefon (perlukan Android SDK)
npm run export:android                       # bundle JS sahaja (semakan cepat tanpa Android SDK)
```

Pada skrin log masuk, masukkan alamat server MP Scanner (cth. `https://scanner.contoh.com`, atau
`http://<IP-LAN>:8080` semasa pembangunan) dan akaun yang dicipta dengan CLI. Alamat lalai boleh
ditetapkan semasa build dengan `EXPO_PUBLIC_API_URL`.

### APK ujian dengan EAS Build (tanpa Android Studio)

Profil `preview` dalam `apps/android/eas.json` membina **APK** untuk dipasang terus pada telefon.
Profil ini **membenarkan pelayan `http://`** (pengecualian yang diluluskan pemilik, untuk ujian
dengan pelayan tanpa HTTPS). Kata laluan dan token dihantar tanpa penyulitan, jadi gunakannya untuk
ujian sahaja. Build lain kekal menyekat `http://`.

Keperluan: akaun Expo percuma (https://expo.dev/signup), komputer dengan Node.js 22 dan git.

1. Klon dan pasang:
   ```bash
   git clone https://github.com/wanismail97/mp-scanner.git
   cd mp-scanner && npm install
   cd apps/android
   ```
2. Log masuk dan cipta projek EAS:
   ```bash
   npx eas-cli@latest login
   npx eas-cli@latest init
   ```
   `apps/android/eas.json` sudah mengandungi ID projek EAS pemilik (`EAS_PROJECT_ID`). Jika anda
   membina dengan akaun Expo lain, `eas init` akan memaparkan `projectId` baharu (ia tidak dapat
   menulis ke `app.config.ts`); gantikan nilai `build.preview.env.EAS_PROJECT_ID` dengannya.
3. Bina APK:
   ```bash
   npx eas-cli@latest build --platform android --profile preview
   ```
   Jawab **Yes** apabila ditanya untuk menjana Android Keystore (disimpan oleh Expo). Build mengambil
   masa kira-kira 10–30 minit (pelan percuma mempunyai giliran). Di akhir build, pautan dan kod QR
   untuk memuat turun APK dipaparkan (juga di https://expo.dev, bahagian Builds).
4. Pada telefon: buka pautan, muat turun APK, benarkan "Install unknown apps" untuk pelayar, dan
   pasang.
5. Buka aplikasi. Pada skrin log masuk, taip alamat pelayan **lengkap dengan `http://`**, cth.
   `http://<IP-VPS>:8080` (tanpa awalan, aplikasi menganggap `https://`). Port tersebut mesti
   terbuka pada firewall VPS.

Tanpa `google-services.json` (fail ini tidak di-commit, jadi tidak dimuat naik ke EAS), push
notification tidak aktif: amaran tetap muncul dalam tab Alerts, dan Telegram boleh digunakan untuk
amaran segera.

### Push notification Android (FCM)

1. Cipta projek di Firebase console dan tambah aplikasi Android dengan package `com.mpscanner.app`
   (atau tetapkan `ANDROID_PACKAGE` semasa build).
2. Muat turun `google-services.json` ke `apps/android/google-services.json` (atau tetapkan
   `GOOGLE_SERVICES_JSON=/laluan/ke/fail`). Fail ini tidak di-commit.
3. Dalam Project settings → Service accounts, jana kunci peribadi (JSON) dan simpan sebagai
   `secrets/fcm-service-account.json` (folder `secrets/` diabaikan oleh git).
4. Dalam `.env`: `MPS_FCM_CREDENTIALS_FILE=/run/secrets/mps/fcm-service-account.json`
   (Docker Compose memasang `./secrets` ke dalam service `scheduler`). Untuk pembangunan tempatan, guna
   laluan penuh fail tersebut.
5. Mulakan semula `scheduler`; log `scheduler_started` patut memaparkan `"push_enabled": true`.
6. Bina aplikasi (`npm run android -w @mp-scanner/android` atau EAS Build), log masuk dan benarkan
   notifikasi. Status push dipaparkan dalam Settings.

### Telegram (Phase 5)

1. Dalam Telegram, buka **@BotFather**, hantar `/newbot` dan salin token bot.
2. Dalam `.env`: `MPS_TELEGRAM_BOT_TOKEN=<token>`; mulakan semula semua service backend
   (worker menanda notifikasi untuk Telegram, scheduler menghantarnya). Log `scheduler_started`
   memaparkan `"telegram_enabled": true`.
3. Hantar `/start` kepada bot anda, kemudian buka
   `https://api.telegram.org/bot<token>/getUpdates` dan salin `message.chat.id`.
4. Dalam Settings (web atau Android): masukkan chat ID, aktifkan "Send alerts to Telegram",
   Save, kemudian **Send test**.

### Cadangan keyword AI (pilihan, Phase 5)

Tetapkan `MPS_ANTHROPIC_API_KEY` (kunci API dari Claude Console) dalam `.env` dan mulakan semula
`api`. Butang **Suggest keywords** muncul dalam borang carian; cadangan hanya ditambah apabila
dipilih. Model lalai `claude-opus-5-6` memerlukan pengekalan data 30 hari pada organisasi
Anthropic; jika organisasi menggunakan zero data retention, tetapkan
`MPS_ANTHROPIC_MODEL=claude-opus-5-5`.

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
npm test                    # Vitest (apps/web, packages/*) dan Jest (apps/android)
npm run e2e -w @mp-scanner/web   # Playwright; perlukan backend berjalan dan pengguna ujian
```

E2E menggunakan `MPS_E2E_EMAIL` / `MPS_E2E_PASSWORD` (lalai `demo@example.com` /
`demo-password-123`) dan menjalankan `npm run dev` sendiri, atau menguji URL sedia ada melalui
`MPS_E2E_BASE_URL` (cth. build production di belakang Nginx).

Ujian integrasi menggunakan `MPS_TEST_DATABASE_URL`
(lalai `postgresql+asyncpg://postgres@localhost:5432/mpscanner_test`) dan `MPS_TEST_VALKEY_URL`
(lalai `valkey://localhost:6379/15`). Pangkalan data ujian dikosongkan semasa ujian.
