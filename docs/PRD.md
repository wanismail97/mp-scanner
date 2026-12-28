# MP Scanner --- Master Blueprint v1.1

## Automation-First Edition

**Produk:** MP Scanner (Marketplace Scanner)\
**Edisi:** Personal\
**Platform:** Android + Web\
**Fokus:** Automated Marketplace Monitoring, Listing Discovery dan Deal
Alerts\
**Versi dokumen:** 1.1

------------------------------------------------------------------------

# 1. Visi Produk

MP Scanner ialah sistem pemantauan marketplace yang membolehkan pengguna
mencari produk, menetapkan kriteria dan memantau listing secara
automatik.

Pengguna tidak perlu membuka setiap marketplace berulang kali. Pengguna
membina profil carian sekali, menetapkan jadual pemantauan, kemudian MP
Scanner mengumpulkan listing yang sepadan ke dalam satu dashboard.

Matlamat utama:

-   Memantau beberapa marketplace dari satu aplikasi.
-   Mengesan listing baharu secepat mungkin mengikut jadual connector.
-   Menapis hasil berdasarkan keyword, harga, lokasi dan keadaan produk.
-   Mengelakkan listing pendua.
-   Mengesan perubahan harga.
-   Menghantar notifikasi kepada Android.
-   Menyediakan sejarah scan dan sejarah listing.

## 1.1 Platform sasaran

  Platform   Peranan
  ---------- ---------------------------------------------------
  Android    Aplikasi utama, notifikasi dan pengurusan carian
  Web        Dashboard penuh dan pengurusan sistem
  Backend    Menjalankan scan, pemprosesan data dan notifikasi

## 1.2 Marketplace sasaran

-   Facebook Marketplace
-   Carousell
-   Shopee
-   Lazada
-   Mudah.my
-   Marketplace tambahan melalui connector baharu

Facebook Marketplace ialah keutamaan pertama kerana ia menyelesaikan
masalah utama produk: pengguna terlepas listing barang terpakai yang
berharga menarik.

------------------------------------------------------------------------

# 2. Pengalaman Pengguna

## 2.1 Aliran utama

1.  Pengguna membuka MP Scanner.
2.  Tekan `New Scan`.
3.  Masukkan nama produk atau keyword.
4.  Pilih marketplace.
5.  Tetapkan harga minimum dan maksimum.
6.  Tetapkan lokasi.
7.  Tetapkan sela scan.
8.  Tetapkan tempoh pemantauan.
9.  Aktifkan scan.
10. MP Scanner menjalankan tugasan di backend.
11. Listing yang sepadan dipaparkan dalam Discover.
12. Android menerima notifikasi apabila listing baharu ditemui.

## 2.2 Contoh konfigurasi

``` json
{
  "name": "iPhone 15 Pro",
  "keywords": ["iPhone 15 Pro", "15 Pro 256GB"],
  "exclude_keywords": ["parts", "broken", "screen only"],
  "price_min": 500,
  "price_max": 1500,
  "currency": "MYR",
  "location": {
    "country": "MY",
    "state": "Kedah",
    "radius_km": 50
  },
  "condition": ["used", "new"],
  "marketplaces": [
    "facebook",
    "carousell",
    "shopee",
    "lazada",
    "mudah"
  ],
  "interval_seconds": 300,
  "duration_seconds": 86400
}
```

------------------------------------------------------------------------

# 3. Technology Stack

  Bahagian             Teknologi
  -------------------- --------------------------------
  Android              React Native + Expo
  Web                  TanStack Start
  UI                   React + Tailwind CSS
  Backend API          Python FastAPI
  Database             PostgreSQL
  Queue                Valkey
  Scheduler            Dedicated scheduler service
  Workers              Python async workers
  Browser automation   Playwright
  Browser runtime      Chromium
  HTML parsing         selectolax / BeautifulSoup
  HTTP client          httpx
  Realtime updates     WebSocket / Server-Sent Events
  Push notification    Firebase Cloud Messaging
  Deployment           Docker Compose + Ubuntu VPS
  Reverse proxy        Nginx

Gunakan Playwright sebagai salah satu komponen browser automation.
Gunakan HTTP client untuk sumber yang sesuai. Connector boleh memilih
execution strategy masing-masing melalui konfigurasi.

Versi dependency perlu dikunci dan diuji dalam environment pembangunan.

------------------------------------------------------------------------

# 4. Seni Bina Keseluruhan

``` mermaid
flowchart TD
    A[Android App] --> API[FastAPI Backend]
    W[Web Dashboard] --> API

    API --> DB[(PostgreSQL)]
    API --> S[Scan Scheduler]

    S --> Q[Valkey Queue]
    Q --> R[Worker Router]

    R --> H[HTTP Workers]
    R --> B[Browser Workers]

    H --> C[Marketplace Connectors]
    B --> C

    C --> N[Listing Normalizer]
    N --> D[Duplicate Detection]
    D --> M[Matching Engine]

    M --> DB
    M --> P[Price Tracking]
    M --> NT[Notification Engine]

    NT --> F[Firebase Push]
    NT --> WS[Web Realtime Events]
```

## 4.1 Komponen utama

### Android App

-   Dashboard.
-   Search Manager.
-   Scan Manager.
-   Listing Discovery.
-   Watchlist.
-   Notification Center.
-   Settings.

### Web Dashboard

-   Dashboard penuh.
-   Search management.
-   Marketplace management.
-   Scan history.
-   Connector health.
-   Listing management.
-   System logs.

### Backend API

-   Authentication.
-   User preferences.
-   Search profiles.
-   Scan schedules.
-   Listing APIs.
-   Notification APIs.
-   Connector configuration.

### Scheduler

-   Membaca jadual aktif.
-   Menentukan masa scan seterusnya.
-   Mencipta scan jobs.
-   Mengurus tempoh pemantauan.
-   Menyambung jadual selepas restart.

### Worker Engine

-   Mengambil job daripada queue.
-   Memilih connector.
-   Menjalankan scan.
-   Menormalkan listing.
-   Menyimpan hasil.
-   Menghantar event kepada matching engine.

------------------------------------------------------------------------

# 5. Marketplace Connector Engine

Connector ialah komponen teras MP Scanner. Setiap marketplace mempunyai
folder, konfigurasi, parser dan ujian tersendiri.

## 5.1 Struktur connector

``` text
connectors/
├── base/
│   ├── connector.py
│   ├── models.py
│   ├── capabilities.py
│   └── exceptions.py
│
├── facebook/
│   ├── connector.py
│   ├── search.py
│   ├── parser.py
│   ├── normalizer.py
│   ├── config.py
│   └── tests/
│
├── carousell/
│   ├── connector.py
│   ├── search.py
│   ├── parser.py
│   ├── normalizer.py
│   ├── config.py
│   └── tests/
│
├── shopee/
├── lazada/
├── mudah/
└── mock/
```

## 5.2 Connector interface

``` python
from typing import Protocol, Any

class MarketplaceConnector(Protocol):

    async def initialize(self) -> None:
        ...

    async def health_check(self) -> dict[str, Any]:
        ...

    async def search(self, criteria: dict[str, Any]) -> list[dict[str, Any]]:
        ...

    async def get_listing(self, listing_ref: str) -> dict[str, Any] | None:
        ...

    async def normalize(self, raw: dict[str, Any]) -> dict[str, Any]:
        ...

    async def close(self) -> None:
        ...
```

## 5.3 Connector execution strategies

Setiap connector boleh menggunakan satu atau gabungan strategi berikut
mengikut reka bentuk connector:

-   HTTP client.
-   Browser automation.
-   HTML parser.
-   Structured data parser.
-   Platform API integration.
-   Feed atau data source integration.
-   User-provided listing URL.
-   Scheduled listing re-check.

Strategi execution tidak perlu diketahui oleh UI. UI hanya berkomunikasi
dengan backend melalui connector interface standard.

## 5.4 Connector metadata

``` json
{
  "id": "facebook",
  "name": "Facebook Marketplace",
  "enabled": true,
  "execution_strategy": "browser",
  "supports_search": true,
  "supports_listing_details": true,
  "supports_price_tracking": true,
  "supports_location_filter": true,
  "health_status": "ready"
}
```

Metadata ini menggambarkan konfigurasi sasaran. Nilai sebenar perlu
datang daripada implementation dan ujian connector.

## 5.5 Normalized listing model

``` json
{
  "marketplace": "facebook",
  "external_id": "listing_123",
  "title": "iPhone 15 Pro 256GB",
  "description": "Example listing",
  "price": 1200,
  "currency": "MYR",
  "condition": "used",
  "location": "Kedah",
  "url": "https://example.com/listing",
  "image_url": null,
  "seller": {
    "name": null,
    "rating": null
  },
  "source_created_at": null,
  "first_seen_at": "2026-12-28T22:00:00Z",
  "last_seen_at": "2026-12-28T22:00:00Z"
}
```

------------------------------------------------------------------------

# 6. Scan Scheduler

Scheduler perlu menjadi service berasingan daripada API dan worker.

## 6.1 Pilihan sela scan

-   1 minit
-   5 minit
-   10 minit
-   15 minit
-   30 minit
-   1 jam
-   Custom interval

## 6.2 Pilihan tempoh

-   1 jam
-   6 jam
-   12 jam
-   24 jam
-   3 hari
-   7 hari
-   Custom duration
-   Until manually stopped

## 6.3 Contoh jadual

``` json
{
  "search_profile_id": "uuid",
  "interval_seconds": 300,
  "duration_seconds": 86400,
  "starts_at": "2026-12-28T23:00:00+08:00",
  "ends_at": "2026-12-29T23:00:00+08:00",
  "status": "active"
}
```

## 6.4 Scan lifecycle

``` mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Queued
    Queued --> Running
    Running --> Completed
    Running --> Partial
    Running --> Failed
    Completed --> WaitingNextRun
    Partial --> WaitingNextRun
    Failed --> WaitingNextRun
    WaitingNextRun --> Queued
    Queued --> Paused
    Running --> Paused
    Paused --> Queued
    WaitingNextRun --> Expired
    Completed --> Expired
```

## 6.5 Scheduler requirements

-   Tiada duplicate job bagi slot scan yang sama.
-   Job mempunyai unique idempotency key.
-   Scheduler boleh recover selepas restart.
-   Tempoh scan dikira menggunakan timestamp database.
-   Job mempunyai timeout.
-   Retry mempunyai exponential backoff.
-   Setiap connector mempunyai concurrency setting.
-   Scan boleh dihentikan serta-merta oleh pengguna.
-   Scan yang tamat tidak dijadualkan semula.

------------------------------------------------------------------------

# 7. Database Schema

Gunakan PostgreSQL sebagai persistent database.

## 7.1 Jadual

  Jadual                  Fungsi
  ----------------------- -----------------------------------------
  `users`                 Pengguna
  `devices`               Peranti dan push token
  `marketplaces`          Marketplace
  `connectors`            Konfigurasi connector
  `search_profiles`       Profil carian
  `search_keywords`       Keyword dan excluded keyword
  `search_marketplaces`   Marketplace pilihan
  `scan_schedules`        Jadual pemantauan
  `scan_runs`             Sejarah scan
  `scan_run_connectors`   Status setiap connector dalam scan
  `listings`              Listing ternormalisasi
  `listing_images`        Metadata imej
  `listing_prices`        Sejarah harga
  `listing_matches`       Padanan listing
  `notifications`         Notifikasi
  `watchlists`            Listing disimpan
  `connector_sessions`    Metadata sesi connector jika diperlukan
  `scan_errors`           Ralat scan

## 7.2 Relationship

``` mermaid
erDiagram
    USERS ||--o{ DEVICES : owns
    USERS ||--o{ SEARCH_PROFILES : creates
    SEARCH_PROFILES ||--o{ SEARCH_KEYWORDS : has
    SEARCH_PROFILES ||--o{ SEARCH_MARKETPLACES : targets
    MARKETPLACES ||--o{ SEARCH_MARKETPLACES : selected
    SEARCH_PROFILES ||--o{ SCAN_SCHEDULES : schedules
    SCAN_SCHEDULES ||--o{ SCAN_RUNS : executes
    SCAN_RUNS ||--o{ SCAN_RUN_CONNECTORS : includes
    MARKETPLACES ||--o{ LISTINGS : provides
    LISTINGS ||--o{ LISTING_PRICES : tracks
    LISTINGS ||--o{ LISTING_MATCHES : matches
    SEARCH_PROFILES ||--o{ LISTING_MATCHES : finds
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ WATCHLISTS : saves
    LISTINGS ||--o{ WATCHLISTS : watched
```

## 7.3 Search profiles

Medan utama:

-   `id`
-   `user_id`
-   `name`
-   `price_min`
-   `price_max`
-   `currency`
-   `location_json`
-   `condition_json`
-   `status`
-   `created_at`
-   `updated_at`

Keyword disimpan dalam `search_keywords` untuk menyokong banyak keyword
dan jenis padanan.

## 7.4 Listings

Medan utama:

-   `id`
-   `marketplace_id`
-   `external_listing_id`
-   `title`
-   `description`
-   `price`
-   `currency`
-   `condition`
-   `location_json`
-   `canonical_url`
-   `source_created_at`
-   `first_seen_at`
-   `last_seen_at`
-   `raw_metadata`

Gunakan unique constraint berdasarkan marketplace dan external listing
ID jika ID tersedia. Sediakan strategi fingerprint sebagai fallback.

## 7.5 Listing price history

Setiap pemerhatian harga baharu disimpan dalam `listing_prices`. Elakkan
menyimpan rekod harga yang sama berulang kali jika tiada perubahan.

------------------------------------------------------------------------

# 8. Matching Engine

Matching engine menentukan sama ada listing memenuhi profil carian.

## 8.1 Matching rules

-   Keyword wajib.
-   Keyword alternatif.
-   Excluded keyword.
-   Harga minimum.
-   Harga maksimum.
-   Lokasi.
-   Radius.
-   Keadaan produk.
-   Marketplace.
-   Listing freshness.

## 8.2 Deal Score

Contoh pemarkahan:

  Kriteria          Markah
  --------------- --------
  Keyword match         30
  Harga                 30
  Lokasi                15
  Condition             15
  Freshness             10
  Jumlah               100

Skor ialah ukuran padanan kepada kriteria pengguna, bukan jaminan
kualiti produk atau penjual.

## 8.3 Duplicate detection

Keutamaan: 1. Marketplace ID + external listing ID. 2. Canonical URL. 3.
Fingerprint gabungan medan listing.

Satu listing boleh dipadankan dengan beberapa search profile tanpa perlu
menyimpan salinan listing yang berasingan.

------------------------------------------------------------------------

# 9. Notification Engine

## 9.1 Jenis notifikasi

-   New listing.
-   Price drop.
-   Listing updated.
-   Search completed.
-   Search expired.
-   Connector error.
-   Scan recovery.

## 9.2 Saluran

-   Android push notification melalui FCM.
-   Web notification.
-   Notification inbox.
-   Telegram sebagai integrasi pilihan.

## 9.3 Deduplication notification

Gunakan unique event key berdasarkan: - User. - Search profile. -
Listing. - Event type. - Perubahan yang dikesan.

Notifikasi listing baharu dihantar sekali bagi setiap padanan yang
layak. Listing yang tidak berubah tidak boleh menghasilkan notifikasi
berulang pada setiap scan.

------------------------------------------------------------------------

# 10. API Design

Base path: `/api/v1`

  Method   Endpoint                    Fungsi
  -------- --------------------------- --------------------
  POST     `/searches`                 Cipta carian
  GET      `/searches`                 Senarai carian
  GET      `/searches/{id}`            Detail carian
  PATCH    `/searches/{id}`            Kemaskini carian
  DELETE   `/searches/{id}`            Padam carian
  POST     `/searches/{id}/start`      Start scan
  POST     `/searches/{id}/pause`      Pause
  POST     `/searches/{id}/resume`     Resume
  GET      `/searches/{id}/runs`       Sejarah scan
  GET      `/listings`                 Listing feed
  GET      `/listings/{id}`            Detail listing
  POST     `/listings/{id}/watch`      Watch listing
  GET      `/notifications`            Notification inbox
  GET      `/marketplaces`             Marketplace
  GET      `/connectors`               Connector list
  GET      `/connectors/{id}/health`   Connector health
  POST     `/connectors/{id}/test`     Test connector

Gunakan pagination, request validation, consistent error format dan
request ID.

------------------------------------------------------------------------

# 11. UI/UX

## 11.1 Design direction

-   Dark premium minimal.
-   Typography bersih.
-   Kad ringkas.
-   Harga menggunakan tabular numerals.
-   Status scan jelas.
-   Animasi kecil dan pantas.
-   Light mode pilihan.

## 11.2 Android navigation

1.  Home
2.  Discover
3.  My Scans
4.  Alerts
5.  Settings

## 11.3 Web navigation

-   Overview
-   Search Profiles
-   Discover
-   Watchlist
-   Scan History
-   Marketplaces
-   Connectors
-   Settings

## 11.4 New Scan form

Medan: - Search name. - Keywords. - Excluded keywords. - Marketplace
selection. - Minimum price. - Maximum price. - Location. - Radius. -
Product condition. - Scan interval. - Monitoring duration. -
Notification preference.

------------------------------------------------------------------------

# 12. Project Repository

``` text
mp-scanner/
├── apps/
│   ├── android/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── hooks/
│   │   └── services/
│   └── web/
│       ├── app/
│       ├── components/
│       ├── features/
│       ├── routes/
│       └── services/
│
├── backend/
│   ├── api/
│   │   ├── routes/
│   │   ├── schemas/
│   │   └── dependencies/
│   ├── core/
│   ├── modules/
│   │   ├── searches/
│   │   ├── scheduler/
│   │   ├── listings/
│   │   ├── matching/
│   │   ├── notifications/
│   │   └── watchlists/
│   ├── connectors/
│   │   ├── base/
│   │   ├── facebook/
│   │   ├── carousell/
│   │   ├── shopee/
│   │   ├── lazada/
│   │   ├── mudah/
│   │   └── mock/
│   ├── browser/
│   │   ├── manager.py
│   │   ├── contexts.py
│   │   └── health.py
│   ├── workers/
│   ├── migrations/
│   ├── tests/
│   └── main.py
│
├── packages/
│   ├── api-client/
│   ├── shared-types/
│   └── ui-tokens/
│
├── infrastructure/
│   ├── docker/
│   ├── nginx/
│   └── scripts/
│
├── docs/
│   ├── PRD.md
│   ├── ARCHITECTURE.md
│   ├── DATABASE.md
│   ├── API.md
│   ├── CONNECTORS.md
│   └── IMPLEMENTATION_PLAN.md
│
├── docker-compose.yml
└── README.md
```

------------------------------------------------------------------------

# 13. MVP Roadmap

## Phase 1 --- Core Engine

-   [ ] Setup FastAPI.
-   [ ] Setup PostgreSQL.
-   [ ] Setup Valkey.
-   [ ] Build scheduler service.
-   [ ] Build worker engine.
-   [ ] Build connector interface.
-   [ ] Build mock connector.
-   [ ] Build listing normalizer.
-   [ ] Build deduplication.
-   [ ] Build matching engine.
-   [ ] Build notification events.
-   [ ] Add automated tests.

**Hasil:** Sistem boleh menerima scan job, menjalankan connector ujian,
menyimpan listing dan menghasilkan event notifikasi.

## Phase 2 --- Web Dashboard

-   [ ] TanStack Start setup.
-   [ ] Authentication.
-   [ ] Dashboard.
-   [ ] Search Manager.
-   [ ] Scan Scheduler UI.
-   [ ] Listing feed.
-   [ ] Scan history.
-   [ ] Marketplace management.
-   [ ] Connector health.

**Hasil:** Semua fungsi pengurusan boleh digunakan melalui Web.

## Phase 3 --- Android App

-   [ ] Expo setup.
-   [ ] Authentication.
-   [ ] Dashboard.
-   [ ] Search Manager.
-   [ ] My Scans.
-   [ ] Listing Discovery.
-   [ ] Watchlist.
-   [ ] Push notification.
-   [ ] Deep linking.

**Hasil:** Pengguna boleh mengurus carian dan menerima notifikasi
melalui Android.

## Phase 4 --- Automated Marketplace Connectors

Cadangan susunan: 1. Facebook Marketplace. 2. Carousell. 3. Mudah.my. 4.
Shopee. 5. Lazada.

Bagi setiap connector: - Implement search flow. - Implement listing
parser. - Implement normalized output. - Implement pagination jika
tersedia. - Implement location dan price filters. - Implement error
handling. - Implement retry policy. - Tambah integration tests. - Tambah
connector health checks.

**Hasil:** Connector yang siap boleh digunakan oleh scheduler dan worker
melalui interface standard.

## Phase 5 --- Intelligence

-   [ ] Price history chart.
-   [ ] Price drop alerts.
-   [ ] Smart Deal Score.
-   [ ] Advanced keyword matching.
-   [ ] Search templates.
-   [ ] Telegram integration.
-   [ ] Optional AI keyword expansion.
-   [ ] Listing comparison.

------------------------------------------------------------------------

# 14. Acceptance Criteria

  Fungsi          Kriteria
  --------------- ------------------------------------------
  Search          Carian boleh dicipta dan disimpan
  Scheduler       Scan berjalan mengikut jadual
  Duration        Scan tamat mengikut tempoh
  Worker          Job diproses tanpa pertindihan
  Connector       Setiap connector mempunyai health status
  Parser          Listing dinormalisasi
  Deduplication   Listing tidak berulang
  Matching        Kriteria harga dan keyword tepat
  Notification    Event dihantar sekali
  Android         Push notification berfungsi
  Web             Search boleh diurus
  Recovery        Sistem pulih selepas restart
  History         Scan dan listing boleh dijejak

------------------------------------------------------------------------

# 15. Deployment

Gunakan Docker Compose pada Ubuntu VPS.

``` text
docker-compose
├── nginx
├── web
├── api
├── scheduler
├── worker-http
├── worker-browser
├── postgres
└── valkey
```

Asingkan browser worker daripada HTTP worker supaya penggunaan RAM
browser tidak menjejaskan API dan scheduler.

Sediakan: - Persistent volume PostgreSQL. - Backup automatik. - Health
checks. - Log rotation. - Resource limits. - Container restart
policies. - Environment-based configuration. - Monitoring CPU, RAM dan
storage.

------------------------------------------------------------------------

# 16. Arahan untuk AI Coding Agent

Anda ialah senior software architect dan full-stack engineer yang
membangunkan MP Scanner.

Baca dokumen projek sebelum mengubah kod. Ikut seni bina modular dan
bina sistem secara berperingkat.

## Keutamaan pembangunan

1.  Core Engine.
2.  Database dan migrations.
3.  Scheduler dan queue.
4.  Worker Engine.
5.  Connector Interface.
6.  Mock Connector.
7.  Matching dan Notification.
8.  Web Dashboard.
9.  Android App.
10. Marketplace Connectors.

## Engineering rules

-   Gunakan typed schemas.
-   Gunakan database migrations.
-   Tulis unit dan integration tests.
-   Gunakan structured logging.
-   Semua worker jobs mesti idempotent.
-   Semua scan jobs mempunyai timeout.
-   Asingkan browser workers dan HTTP workers.
-   Jangan letakkan business logic dalam UI.
-   API menjadi sumber data utama.
-   Gunakan pagination untuk listing feed.
-   Jangan menyimpan data mock sebagai data sebenar.
-   Dokumentasikan setiap connector.
-   Kemas kini dokumentasi apabila schema atau API berubah.

## Workflow setiap fasa

1.  Baca keperluan.
2.  Pecahkan kepada task kecil.
3.  Implementasi.
4.  Jalankan tests.
5.  Semak lint dan type errors.
6.  Semak database migration.
7.  Semak performance.
8.  Kemas kini dokumentasi.
9.  Laporkan fail yang berubah.
10. Senaraikan isu yang belum selesai.

Jangan membangunkan semua fasa dalam satu perubahan besar. Selesaikan
dan uji satu fasa sebelum bergerak ke fasa seterusnya.

------------------------------------------------------------------------

# 17. Product Definition

  Perkara          Keputusan
  ---------------- --------------------------------------------
  Nama             MP Scanner
  Product type     Personal marketplace scanner
  Platform         Android + Web
  Backend          FastAPI
  Web              TanStack Start
  Android          React Native + Expo
  Database         PostgreSQL
  Queue            Valkey
  Browser engine   Playwright
  Worker           Python
  Deployment       Docker + Ubuntu VPS
  Marketplace      Facebook, Carousell, Shopee, Lazada, Mudah
  Business model   Personal use
  AI               Optional future enhancement

# 18. Prinsip Pembangunan

**AUTOMATION FIRST. MODULAR CONNECTORS. ONE CENTRAL ENGINE.**

MP Scanner mesti mempunyai satu enjin pusat yang menguruskan semua
carian, jadual, listing, padanan dan notifikasi.

Setiap marketplace ialah connector tersendiri. Kaedah pelaksanaan
connector boleh berbeza, tetapi output mesti menggunakan normalized
listing model yang sama.

Matlamat akhir ialah membina personal marketplace scanner yang sentiasa
memantau carian pilihan pengguna dan menghantar makluman apabila listing
yang sepadan ditemukan.
