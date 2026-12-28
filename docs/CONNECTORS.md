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
`supports_pagination`) dan nilai lalai `concurrency`, `timeout_seconds`, `max_attempts`.

### Execution strategy dan routing worker

`execution_strategy`: `http`, `browser`, `api`, `feed`, `mock`. Connector `browser` dihantar
ke queue `browser` (browser worker); yang lain ke queue `http`. UI tidak perlu tahu strategi.

### Ralat (`connectors/base/exceptions.py`)

| Ralat | Retry? |
|-------|--------|
| `ConnectorUnavailable` | Ya |
| `ConnectorTimeout` | Ya |
| `RateLimited(retry_after_seconds)` | Ya (menghormati `retry_after`) |
| `ParseError` | Tidak |
| `ConfigurationError` | Tidak |

Item yang gagal dinormalisasi direkod dalam `scan_errors` (`InvalidListing`) dan dilangkau;
ia tidak menggagalkan keseluruhan scan.

### Registry dan sync

`connectors/registry.py` menyenaraikan connector yang ada dalam kod. Semasa API, scheduler
dan worker bermula, `connectors/sync.py` menyegerakkan metadata ke jadual `marketplaces` dan
`connectors`. Tetapan operasi dalam DB (`enabled`, `concurrency`, `timeout_seconds`,
`max_attempts`, `config`) tidak ditimpa.

### Menambah connector baharu (Phase 4)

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
