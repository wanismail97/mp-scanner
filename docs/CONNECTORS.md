# Connectors — MP Scanner

Connector ialah komponen teras (blueprint seksyen 5). Setiap marketplace mempunyai folder
sendiri di `backend/connectors/<id>/` dengan `connector.py`, `search.py`, `parser.py`,
`normalizer.py`, `config.py` dan `tests/`.

## Interface

`backend/connectors/base/connector.py` — `MarketplaceConnector` (Protocol) dan `BaseConnector`:

| Method | Tujuan |
|--------|--------|
| `initialize()` | Sediakan sumber (klien HTTP, browser context, config) |
| `health_check() -> dict` | `{"status": "ready" \| "degraded" \| "down", ...}` |
| `search(criteria: SearchCriteria) -> list[dict]` | Item mentah daripada marketplace |
| `get_listing(listing_ref) -> dict \| None` | Detail satu listing (jika disokong) |
| `normalize(raw) -> NormalizedListing` | Tukar item mentah kepada model standard (5.5) |
| `close()` | Lepaskan sumber |

Nota: blueprint 5.2 menggunakan `dict`; pelaksanaan menggunakan model bertaip
(`SearchCriteria`, `NormalizedListing`) mengikut peraturan "Gunakan typed schemas".

Setiap connector mengisytiharkan `metadata: ConnectorMetadata` (5.4): `id`, `name`,
`marketplace_id`, `execution_strategy`, `capabilities` (`supports_search`,
`supports_listing_details`, `supports_price_tracking`, `supports_location_filter`,
`supports_pagination`, `requires_session`) dan nilai lalai `concurrency`, `timeout_seconds`,
`max_attempts`, `enabled_by_default`.

Constructor: `BaseConnector(config, *, session=None)`. `config` ialah override daripada
`connectors.config` dan disahkan dengan `config_model` (Pydantic, `extra="forbid"`). `session`
ialah sesi tersimpan (dinyahsulit) untuk connector `requires_session`.

### Kawasan carian

`SearchCriteria.locations` ialah senarai kawasan; `[]` = seluruh Malaysia. `criteria.areas()`
memberi satu salinan kriteria bagi setiap kawasan (`location` diisi). Connector yang
`supports_location_filter` membuat satu carian bagi setiap kawasan, dengan `max_results` bagi
**setiap kawasan** dan ID pendua dibuang merentas kawasan. Connector tanpa penapis lokasi membuat
satu carian; padanan lokasi kemudian dibuat oleh rule `location` (lihat `docs/ARCHITECTURE.md`).

### Execution strategy dan routing worker

`execution_strategy`: `http`, `browser`, `api`, `feed`, `mock`. Connector `browser` dihantar
ke queue `browser` (browser worker); yang lain ke queue `http`. UI tidak perlu tahu strategi.

### Ralat (`connectors/base/exceptions.py`)

| Ralat | Retry? |
|-------|--------|
| `ConnectorUnavailable` | Ya |
| `ConnectorTimeout` | Ya |
| `RateLimited(retry_after_seconds)` | Ya (menghormati `retry_after`) |
| `ParseError` | Tidak (struktur halaman berubah) |
| `ConfigurationError` | Tidak |
| `Blocked` | Tidak — marketplace menyekat (challenge / akses ditolak). Connector ditanda `down` (`reason: blocked`) |
| `SessionRequired` | Tidak — sesi log masuk tiada / tamat. Connector ditanda `down` (`reason: session_required`) |

Item yang gagal dinormalisasi direkod dalam `scan_errors` (`InvalidListing`) dan dilangkau;
ia tidak menggagalkan keseluruhan scan.

### Registry dan sync

`connectors/registry.py` menyenaraikan connector yang ada dalam kod. Semasa API, scheduler
dan worker bermula, `connectors/sync.py` menyegerakkan metadata ke jadual `marketplaces` dan
`connectors`. Tetapan operasi dalam DB (`enabled`, `concurrency`, `timeout_seconds`,
`max_attempts`, `config`) tidak ditimpa. Marketplace sebenar dimasukkan dalam keadaan
**dinyahaktif** (`enabled_by_default = False`); pemilik mengaktifkannya di halaman Marketplaces
dan Connectors. Hanya `mock` aktif secara lalai.

## Infrastruktur bersama (Phase 4)

| Fail | Fungsi |
|------|--------|
| `base/http.py` | `HttpFetcher` (httpx): jarak minimum antara permintaan per connector per proses (`min_request_interval_seconds`), retry dalam permintaan untuk ralat rangkaian / 5xx (`request_retries`), pemetaan status (429 → `RateLimited` dengan `Retry-After`, 401 → `SessionRequired`, 403 → `Blocked`, 5xx → `ConnectorUnavailable`, 4xx lain → `ConnectorError`), pengesan halaman challenge |
| `base/http_connector.py` | `HttpConnector`: gelung keyword × halaman, dedupe, berhenti apabila halaman tidak membawa item baharu atau `max_results` dicapai; health check standard |
| `base/extract.py` | Pembantu parser: harga RM, negeri Malaysia, tarikh, `__NEXT_DATA__`, JSON dalam `<script>`, JSON-LD, pautan (selectolax) |
| `base/browser.py` | `BrowserRuntime` (Playwright Chromium, satu context per carian dengan cookie sesi), pengumpul respons JSON |
| `sessions.py` | Sesi tersulit dalam `connector_sessions` |

### Health check

Setiap connector sebenar menjalankan **satu carian sebenar** (`health_query`, lalai "iphone"):

| Keputusan | Status | `reason` |
|-----------|--------|----------|
| Listing diparse dan dinormalisasi | `ready` | — |
| Halaman dikenali tetapi tiada listing | `degraded` | `no_listings_parsed` |
| Listing gagal dinormalisasi | `degraded` | `normalize_failed` |
| Disekat | `down` | `blocked` |
| Tiada sesi aktif | `down` | `session_required` |
| Ralat lain | `down` | `error` |

Worker juga menanda connector apabila scan gagal kerana `Blocked` atau `SessionRequired`
(`health_details` mengandungi `reason`, `error`, `scan_run_id`). Bagi connector bersesi, sesi yang
gagal ditanda (`blocked` / `session_required`) dan `health_details` turut mengandungi `session`
(label) dan `active_sessions`. Connector ditanda `degraded` jika masih ada sesi aktif lain, dan
`down` jika tiada.

### Dasar sekatan (tiada bypass)

Connector **tidak** memintas perlindungan anti-bot: tiada penyelesaian CAPTCHA, tiada
stealth / fingerprint evasion, tiada putaran proxy. Apabila disekat, connector berhenti,
melaporkan `blocked`, dan worker tidak mencuba semula. Kadar permintaan dihadkan (lalai 3 s
antara permintaan, `concurrency` 1).

**Pengecualian yang diluluskan pemilik (30 Dis 2026): giliran beberapa akaun.** Pemilik boleh
menyimpan beberapa sesi cookie (akaun sendiri) bagi satu connector, dan setiap scan menggunakan
sesi seterusnya secara bergilir (scan 1 → akaun A, scan 2 → akaun B, …). Had keselamatan: sesi yang
disekat atau diminta log masuk semula ditanda dan tidak digunakan lagi sehingga cookie baharu
ditampal; scan yang gagal **tidak** dicuba semula dengan akaun lain dalam job yang sama; tiada
proxy, stealth atau penyelesaian CAPTCHA.

### Sesi log masuk (`connector_sessions`)

Untuk connector `requires_session` (Facebook). Pemilik mengeksport cookie daripada pelayar yang
telah log masuk (contoh: sambungan Cookie-Editor → Export JSON) dan menampalnya di halaman
Connectors → Sessions (`POST /connectors/{id}/sessions`). Format diterima: senarai cookie
(Cookie-Editor / Playwright), objek `{"cookies": [...]}` (Playwright `storage_state`) atau
header `Cookie: a=b; c=d`.

Satu connector boleh mempunyai beberapa sesi (akaun), sehingga had dalam Settings → Connector
sessions (lalai 5, maksimum 20). Giliran (`connectors/sessions.py` `pick_session`):

- Setiap job scan mengambil sesi `active` yang `last_used_at` paling lama (yang belum pernah
  digunakan dahulu), kemudian menanda `last_used_at` dan `use_count`. Dengan tiga sesi, urutan
  ialah A, B, C, A, … Baris dikunci (`FOR UPDATE SKIP LOCKED`) supaya worker serentak mengambil
  sesi berbeza.
- Health check dan Test hanya melihat sesi seterusnya; giliran tidak berubah.
- Sesi yang tamat tempoh ditanda `expired`; sesi yang tidak boleh dinyahsulit ditanda
  `unreadable`; sesi yang menyebabkan `Blocked` / `SessionRequired` ditanda `blocked` /
  `session_required`. Semua dilangkau sehingga cookie diganti (`PATCH`), yang mengembalikan
  status `active`.

Cookie disulitkan (Fernet; kunci diterbitkan dengan HKDF-SHA256 daripada
`MPS_AUTH_SECRET_KEY`) sebelum disimpan. API hanya memulangkan ringkasan (bilangan dan nama
cookie, tarikh tamat), tidak pernah nilai. Menukar `MPS_AUTH_SECRET_KEY` menjadikan sesi lama
tidak boleh dibaca — tampal semula.

### Konfigurasi (`connectors.config`)

Semua URL, laluan dan nama parameter boleh diubah melalui `PATCH /connectors/{id}`
(`{"config": {...}}`, hanya kunci yang berbeza daripada lalai; `{}` = lalai). Ini disengajakan:
struktur laman **belum disahkan terhadap laman sebenar** (lihat di bawah), jadi pembetulan
kecil boleh dibuat tanpa ubah kod. Kunci HTTP bersama:

| Kunci | Lalai | Fungsi |
|-------|-------|--------|
| `base_url` | ikut connector | Asas URL |
| `user_agent` | `MPS_CONNECTOR_USER_AGENT` | User-Agent |
| `request_timeout_seconds` | 20 | Timeout satu permintaan |
| `min_request_interval_seconds` | 3 | Jarak minimum antara permintaan |
| `request_retries` | 1 | Retry segera untuk ralat rangkaian / 5xx |
| `max_pages` | 2 | Halaman maksimum per keyword |
| `health_query` | `iphone` | Carian health check |

### ⚠️ Pengesahan terhadap laman sebenar

**Facebook Marketplace** telah disahkan terhadap laman sebenar pada deploy pemilik (scan berjadual
menjumpai dan memadankan listing sebenar tanpa ralat). Connector lain belum disahkan.

Container pembangunan tidak boleh mencapai laman marketplace. Parser ditulis berdasarkan
pengetahuan umum tentang struktur laman dan diuji dengan **fixture sintetik** (bertanda
"SYNTHETIC" dalam `connectors/<id>/tests/fixtures/`), bukan tangkapan halaman sebenar. Parser
mencari data berstruktur dahulu (`__NEXT_DATA__`, `window.initialState`, JSON dalam script,
JSON-LD) dan pautan HTML sebagai sandaran. Halaman tanpa data yang dikenali menimbulkan
`ParseError` supaya perubahan susun atur kelihatan dalam health (`degraded` / `down`).

### Menambah connector baharu

1. Cipta `backend/connectors/<id>/` mengikut struktur di atas.
2. Laksanakan `BaseConnector` dan isytiharkan `metadata`.
3. Daftar kelas dalam `connectors/registry.py`.
4. Tambah ujian dalam `backend/connectors/<id>/tests/`.
5. Dokumentasikan connector dalam fail ini.

---

## Connector: `mock`

| Perkara | Nilai |
|---------|-------|
| Marketplace | `mock` — "Mock Marketplace (test data)" |
| Execution strategy | `mock` (queue `http`) |
| Capabilities | search, listing details, price tracking, location filter |
| Lalai | concurrency 2, timeout 30 s, max attempts 3 |
| Diaktifkan oleh | `MPS_ENABLE_MOCK_CONNECTOR=true` |

Untuk pembangunan dan ujian sahaja. Semua listing bertanda `marketplace = "mock"`,
`raw_metadata.mock = true` dan URL di bawah domain `mock.mp-scanner.invalid`, jadi ia tidak
boleh dikelirukan dengan data sebenar.

Aliran: `search.py` menghasilkan payload JSON "mentah" (medan `item_id`, `name`, `amount`,
`ccy`, `state`, `cond`, `link`, …) → `parser.py` mengesahkan payload → `normalizer.py`
memetakannya ke `NormalizedListing`.

Konfigurasi (`connectors.config`, JSONB):

| Kunci | Lalai | Fungsi |
|-------|-------|--------|
| `items` | `null` | Katalog tetap; jika ditetapkan, carian memulangkan item ini (ditapis ikut keyword) |
| `items_per_keyword` | `5` | Bilangan item dijana per keyword jika `items` tiada |
| `delay_seconds` | `0` | Simulasi kelewatan (uji timeout / pause) |
| `fail_times` | `0` | Gagal N kali dahulu (uji retry) |
| `fail_retryable` | `true` | Jenis kegagalan simulasi |
| `healthy` | `true` | Keputusan `health_check` |

---

## Connector: `facebook` — Facebook Marketplace

| Perkara | Nilai |
|---------|-------|
| Execution strategy | `browser` (queue `browser`, service `worker-browser`) |
| Capabilities | search, price tracking, location filter, pagination (scroll), **requires session** |
| Lalai | concurrency 1, timeout 180 s, max attempts 2 |

Aliran: Playwright Chromium dibuka dengan cookie sesi pemilik → `/marketplace/{location}/search/
?query=…&sortBy=creation_time_descend&exact=false&radius=…&minPrice=…&maxPrice=…` → semak akses
(halaman login → `SessionRequired`; `/checkpoint/` → `Blocked`) → kumpul listing daripada JSON
terbenam dalam halaman dan respons `/api/graphql/` semasa scroll (`max_scrolls`) → nod
dengan `marketplace_listing_title` + `id`; item terjual / tersembunyi dilangkau.

Lokasi: negeri setiap kawasan carian dipetakan ke slug bandar (`locations`, contoh Kedah →
`alorsetar`, Pulau Pinang → `penang`, Pahang → `kuantan`); bandar tanpa negeri guna
`default_location` (`kualalumpur`). Radius daripada kawasan atau `default_radius_km` (40), maksimum
500. Setiap kawasan dicari sebagai halaman berasingan (sehingga `max_results` listing baharu bagi
setiap kawasan; ID pendua dibuang).

Anywhere (tiada kawasan): Facebook tidak mempunyai carian seluruh negara, jadi connector mencari di
sekitar setiap slug dalam `anywhere_locations` (lalai `kualalumpur`, `kuching`, `kotakinabalu`) pada
radius `anywhere_radius_km` (lalai 500) — meliputi Semenanjung, Sarawak dan Sabah. Ini 3 muatan
halaman bagi setiap keyword. Senarai kosong = hanya `default_location` (tingkah laku lama).

Sesi: cookie `c_user` dan `xs` wajib. `expires_at` = tarikh tamat terawal antara keduanya.
Tanpa sesi, health = `down / session_required` dan browser tidak dibuka.

> Menggunakan akaun peribadi untuk automasi melanggar terma Meta; akaun mungkin disekat.
> Pemilik telah menerima risiko ini.

Config: `base_url`, `search_path`, `default_location`, `locations`, `default_radius_km`,
`anywhere_locations`, `anywhere_radius_km`, `sort`,
`max_scrolls` (3), `scroll_wait_seconds` (2), `navigation_timeout_seconds` (45), `skip_sold`,
`user_agent`, `health_query`. Pelayar: `MPS_BROWSER_EXECUTABLE_PATH`, `MPS_BROWSER_HEADLESS`.

## Connector: `carousell` — Carousell Malaysia

| Perkara | Nilai |
|---------|-------|
| Execution strategy | `http` |
| Capabilities | search, price tracking |
| Lalai | concurrency 1, timeout 120 s, max attempts 3 |

`GET /search/{query}?sort_by=3&price_start=…&price_end=…` (terbaru dahulu). Parser membaca
`window.initialState` / `__NEXT_DATA__` / JSON script untuk objek `listingCard` (medan biasa
atau blok paparan `belowFold` / `aboveFold`), sandaran pautan `/p/…-{id}/`. Satu halaman
(`max_pages` 1) kerana halaman seterusnya dimuat melalui API dalaman. Tiada penapis lokasi.

Config: `search_path`, `sort_param`, `sort_newest_value`, `price_min_param`, `price_max_param`,
`listing_path`, `extra_params`.

## Connector: `mudah` — Mudah.my

| Perkara | Nilai |
|---------|-------|
| Execution strategy | `http` |
| Capabilities | search, price tracking, location filter, pagination |
| Lalai | concurrency 1, timeout 120 s, max attempts 3 |

`GET /{region}/for-sale?q=…&o={page}` — region daripada negeri carian (`regions`, contoh
Pulau Pinang → `penang`), lalai `malaysia`. Parser: `__NEXT_DATA__` → JSON script → JSON-LD →
pautan iklan `…-{id}.htm`. Parameter harga tidak dihantar secara lalai (`price_min_param` /
`price_max_param` = `null`) kerana namanya belum disahkan; penapisan harga tetap dibuat oleh
matcher.

Config: `search_path`, `default_region`, `regions`, `query_param`, `page_param`,
`price_min_param`, `price_max_param`, `extra_params`.

## Connector: `shopee` — Shopee Malaysia

| Perkara | Nilai |
|---------|-------|
| Execution strategy | `http` (endpoint JSON) |
| Capabilities | search, price tracking, location filter, pagination |
| Lalai | concurrency 1, timeout 120 s, max attempts 2 |

`GET /api/v4/search/search_items?keyword=…&by=ctime&order=desc&limit=60&newest={offset}
&price_min=…&price_max=…&locations={negeri}`. Harga dibahagi `price_scale` (100000).
`external_id` = `{shopid}.{itemid}`. Kod `error` bukan sifar (contoh 90309999, pengesahan
anti-bot) → `Blocked`. Shopee lazimnya memerlukan pengesahan untuk API ini, jadi connector ini
dijangka kerap `blocked`.

Config: `search_api_path`, `page_size`, `sort_by`, `image_base_url`, `price_scale`,
`send_location_filter`, `extra_params`.

## Connector: `lazada` — Lazada Malaysia

| Perkara | Nilai |
|---------|-------|
| Execution strategy | `http` (endpoint JSON) |
| Capabilities | search, price tracking, pagination |
| Lalai | concurrency 1, timeout 120 s, max attempts 2 |

`GET /catalog/?ajax=true&q=…&page=…&price={min}-{max}`. Parser membaca `mods.listItems`;
halaman seterusnya selagi `page × pageSize < totalResults`. Halaman "punish" / slider
(`_____tmd_____`, `x5secdata`, `punish`) → `Blocked`.

Config: `catalog_path`, `sort`, `extra_params`.
