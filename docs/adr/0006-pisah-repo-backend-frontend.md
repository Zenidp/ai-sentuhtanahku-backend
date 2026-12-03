# ADR-0006: Backend & frontend dipisah menjadi dua repo, masing-masing dengan Docker Compose sendiri

- Status: **Diterima**, 3 Des 2026
- Menggantikan: penggabungan monorepo `Zenidp/ai-sentuhtanahku` (Jul 2026), serta bagian
  "satu `docker-compose.yml`" di [ADR-0002](0002-docker-postgres-lokal.md)

## Konteks
Sejak Jul 2026 backend (`apps/api`) dan frontend (`apps/web`) ada dalam satu monorepo dengan
satu `docker-compose.yml` di root. Di server, `git pull` selalu menarik keduanya dan
`make up` membangun ulang keduanya. User ingin pull, build, dan deploy tiap bagian secara
terpisah.

## Keputusan
- Dua repo: **`ai-sentuhtanahku-backend`** (isi `apps/api` di root, plus `docs/`, `infra/`,
  ADR, ROADMAP) dan **`ai-sentuhtanahku-frontend`** (isi `apps/web` di root). Riwayat git
  diambil dengan `git subtree split` dari branch `feat/docker-local`.
- **Dokumentasi proyek (ROADMAP, ADR, ARCHITECTURE, KNOWLEDGE-BASE) tinggal di repo backend.**
  Repo frontend hanya punya README + CLAUDE.md yang menautkan ke sini.
- **Database hanya di compose backend.** Satu Postgres (pgvector) dengan dua database:
  `senta_kb` (API) dan `senta_web` (frontend: user/chat). Compose backend membuat network
  bernama tetap `senta-net`. Compose frontend bergabung ke network itu sebagai `external`
  dan memakai hostname `db` dan `api`.
- Nama project compose backend tetap `senta`, sehingga volume `senta_db-data` dari monorepo
  terpakai ulang tanpa migrasi data.
- Repo monorepo lama tidak diubah dan tetap menjadi sumber deploy produksi (Render + Vercel)
  sampai keduanya disambungkan ulang ke repo baru. Setelah itu monorepo diarsipkan.

## Konsekuensi
- ➕ `git pull && make up` per repo hanya membangun ulang bagian yang berubah.
- ➕ CI per repo lebih ringan (Python saja / Node saja).
- ➖ Frontend bergantung pada backend sudah jalan di mesin yang sama (network `senta-net`).
  Untuk frontend di mesin lain, isi `POSTGRES_URL` dan `SENTA_API_URL` di `.env` frontend
  dengan alamat yang bisa dijangkau, lalu hapus blok `networks` external.
- ➖ Perubahan kontrak API (`/api/chat`) yang menyentuh kedua sisi kini dua PR terpisah.
  Jaga kompatibilitas mundur di API.
- ➖ `POSTGRES_PASSWORD` dan `SENTA_API_KEY` harus disalin manual ke `.env` frontend
  (tidak lagi satu `.env` bersama).
- ➖ Riwayat sebelum monorepo (repo `ai-sentuhtanahku-api`/`-ui` lama) tidak terbawa
  `subtree split` karena file dipindah ke `apps/`. Riwayat lengkap tetap di monorepo yang diarsipkan.
