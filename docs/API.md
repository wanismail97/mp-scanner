# API — MP Scanner

Base path: `/api/v1`. Dokumentasi interaktif OpenAPI: `GET /docs` (dijana oleh FastAPI).

Phase 1 tiada authentication (Phase 2). Semua permintaan bertindak sebagai pengguna pemilik
yang ditetapkan oleh `MPS_DEFAULT_USER_EMAIL`.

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
  Kod: `validation_error` (422), `not_found` (404), `conflict` (409), `internal_error` (500).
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
| GET | `/listings/{id}` | Detail listing + sejarah harga + imej + padanan + `watched` |
| POST | `/listings/{id}/watch` | Tambah ke watchlist (201 baharu, 200 jika sudah ada) |
| GET | `/notifications` | Notification inbox (`?event_type=&unread_only=`) |
| GET | `/marketplaces` | Senarai marketplace |
| GET | `/connectors` | Senarai connector + metadata (5.4) |
| GET | `/connectors/{id}/health` | Jalankan health check dan simpan status |
| POST | `/connectors/{id}/test` | Dry-run carian connector (tiada data disimpan) |

Tambahan operasi (di luar `/api/v1`): `GET /healthz` — semakan DB + Valkey untuk Docker health check.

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
  "location": {"country": "MY", "state": "Kedah", "radius_km": 50},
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
| `location` | `country`, `state`, `city`, `radius_km`, `coordinates {lat, lon}` — semuanya pilihan |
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
