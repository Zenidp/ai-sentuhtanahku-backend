# ADR-0002: Full stack Docker + Postgres/pgvector menggantikan Supabase & Neon

- Status: **Diterima** — 1 Des 2026

## Konteks
Produksi lama tersebar di layanan free tier: Render (API, cold start), Supabase (KB,
ter-pause setelah ~7 hari idle → 502), Neon (DB web), Vercel (web). Infrastruktur server
dev sudah tersedia dan target berikutnya adalah deploy ke sana.

## Keputusan
- Seluruh stack jalan via `docker-compose.yml`: `db` (pgvector/pgvector:pg17, satu instance,
  dua database `senta_kb` & `senta_web`), `api`, `web-migrate` (migrasi Drizzle sekali jalan), `web`.
- API mengakses DB langsung lewat `DATABASE_URL` (psycopg), bukan REST Supabase. Karena
  Supabase juga Postgres, kode yang sama tetap bisa diarahkan ke Supabase selama transisi.
- Data KB awal diisi dari `data/kb_snapshot.json` dengan embedding dibuat ulang
  (`make seed`), bukan `pg_dump` — tidak butuh kredensial DB Supabase dan sekaligus mengisi
  kolom cadangan bge-m3.
- Redis tidak ikut (jawaban dikirim sekaligus, resumable stream tidak berguna).
- Data user/chat lama di Neon tidak dimigrasi; lingkungan dev mulai kosong.

## Konsekuensi
- ➕ Tidak ada lagi pause/cold start; satu perintah `make up`.
- ➕ Diverifikasi: hasil vector search lokal identik dengan produksi untuk 7/8 pertanyaan uji
  (selisih similarity ±0.002; 1 beda di peringkat ke-3 yang skornya nyaris seri).
- ➖ Backup DB jadi tanggung jawab sendiri (belum ada — tambahkan sebelum produksi).
- ➖ Butuh reverse proxy + HTTPS di server dev untuk cookie sesi yang aman.
