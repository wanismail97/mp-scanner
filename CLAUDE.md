# CLAUDE.md

## Bahasa

Sentiasa berkomunikasi dengan pemilik projek dalam **bahasa Melayu** (laporan, soalan,
ringkasan). Kod, komen kod dan mesej commit kekal dalam bahasa Inggeris.

## Sumber keperluan

- `docs/PRD.md` ialah Master Blueprint v1.1 — baca sebelum mengubah kod.
- Ikut blueprint. Jangan tambah ciri atau perubahan di luar blueprint tanpa persetujuan
  pemilik; senaraikan keputusan reka bentuk yang dibuat sendiri dalam laporan.
- Bina satu fasa pada satu masa (blueprint seksyen 13 dan 16). Status fasa:
  `docs/IMPLEMENTATION_PLAN.md`.

## Semakan sebelum commit

```bash
cd backend && uv run ruff check . && uv run mypy . && uv run pytest
npm run lint && npm run typecheck && npm test      # dari root repo (frontend)
```

Selepas mengubah schema API: `npm run generate:types` dan commit `packages/shared-types`.
Biome tidak memformat Markdown (`biome.json`); jangan formatkan `docs/PRD.md`.

Kemas kini dokumentasi dalam `docs/` apabila schema atau API berubah.
