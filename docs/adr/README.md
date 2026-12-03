# Architecture Decision Records (ADR)

Catatan keputusan penting: **apa** yang diputuskan, **kenapa**, dan **konsekuensinya**.
Jangan ubah ADR lama untuk membalik keputusan — tulis ADR baru yang menggantikannya
(set status lama menjadi "Digantikan oleh ADR-xxxx").

| No | Judul | Status |
|---|---|---|
| [0001](0001-tanpa-model-ai-di-server.md) | Tidak ada model AI di server; semua AI lewat API gratis | Diterima |
| [0002](0002-docker-postgres-lokal.md) | Full stack Docker + Postgres/pgvector sebagai pengganti Supabase/Neon | Diterima |
| [0003](0003-embedding-gemini-cadangan-bge.md) | Embedding Gemini + cadangan bge-m3 Cloudflare | Sebagian digantikan ADR-0005 |
| [0004](0004-fallback-chain-di-konfigurasi.md) | Fallback chain LLM gratis di file konfigurasi + circuit breaker | Diterima |
| [0005](0005-gemini-embedding-acuan-tunggal.md) | Gemini embedding acuan tunggal + cache; bge-m3 opsional (default mati) | Diterima |
| [0006](0006-pisah-repo-backend-frontend.md) | Backend & frontend dipisah jadi dua repo, Docker Compose masing-masing | Diterima |

Template: salin salah satu file, beri nomor berikutnya, isi Konteks / Keputusan / Konsekuensi.
