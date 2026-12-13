# CLAUDE.md — Senta Backend (Sentuh Tanahku AI)

Chatbot RAG layanan pertanahan BPN/Kementerian ATR untuk masyarakat seluruh Indonesia.
Repo ini = **backend** (FastAPI + Postgres/pgvector) + seluruh dokumentasi proyek.
Frontend (Next.js) di repo terpisah `ai-sentuhtanahku-frontend` ([ADR-0006](docs/adr/0006-pisah-repo-backend-frontend.md)).
Bahasa kerja & dokumentasi: **Indonesia**.

## Mulai sesi di sini
1. Baca **[docs/ROADMAP.md](docs/ROADMAP.md)** — status fase, apa yang sedang/akan dikerjakan.
2. Kalau menyentuh arsitektur/keputusan: **[docs/adr/](docs/adr/)** (jangan langgar ADR tanpa ADR baru).
3. Alur sistem: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
4. Setelah menyelesaikan pekerjaan: centang/ubah ROADMAP.md, dan tulis ADR bila ada keputusan baru.
   ROADMAP juga mencatat pekerjaan frontend — perbarui di sini.

## Aturan keras (dari user)
- **Tidak ada model AI di server** — embedding & LLM wajib lewat API gratis. Jangan usulkan
  Ollama/TEI/model lokal. ([ADR-0001](docs/adr/0001-tanpa-model-ai-di-server.md))
- **LLM = model gratis, fallback chain urut terbaik → terendah**, dikonfigurasi di
  `config/llm_chain.toml`. Model mati → `enabled = false` + alasan, jangan dihapus.
- **Embedding: Gemini `gemini-embedding-001` (768) = acuan TUNGGAL** + cache pertanyaan di Postgres.
  bge-m3 (Cloudflare, kolom `embedding_bge`) hanya mode darurat `EMBEDDING_FALLBACK=bge`, default `none`.
  Semua kalibrasi/evaluasi mengacu ke Gemini. ([ADR-0005](docs/adr/0005-gemini-embedding-acuan-tunggal.md))
- **Commit message: JANGAN pakai trailer `Co-Authored-By`.**
- Kerjakan di branch, jangan langsung di `main`.
- Repo **publik**: jangan pernah commit secret. `.env` di-gitignore; pakai `.env.example`.
- Kontrak `/api/chat` dipakai frontend dari repo lain → jaga kompatibilitas mundur.

## Perintah
```bash
make up / make down / make logs / make ps   # Docker: db + api (network senta-net)
make seed                                   # isi KB dari data/kb_snapshot.json
make llm-status                             # status fallback chain + circuit breaker
make kb-add FILE=data/x.json ARGS=--commit  # tambah dokumen KB
make kb-export                              # DB → data/kb_snapshot.json (lalu commit)
make test                                   # pytest + ruff (butuh .venv)
```
Lokal (mesin user): API http://127.0.0.1:8000/docs · DB 127.0.0.1:5433 · web (repo frontend) http://127.0.0.1:3300.
Port 3000 & 5432 dipakai service lain milik user → `.env` berisi `DB_PORT=5433` (dan `WEB_PORT=3300` di frontend).
JANGAN pakai port 3000 untuk Senta di mesin ini.

## Peta kode
- `app/` — `main.py` (route+auth), `config.py` (semua env, auto-load `.env` root repo), `db.py` (pgvector),
  `embedding.py`, `llm.py` (chain+circuit breaker), `prompt.py` (persona), `redact.py`.
- `main.py` (root) hanya shim (`uvicorn main:app` di Render tetap jalan).
- `scripts/` — `seed_kb.py`, `tambah_kb.py`, `export_kb.py`; `legacy/` jangan dipakai.
- `docker-compose.yml` (db + api), `Makefile`, `infra/postgres/init/` (membuat DB `senta_web` untuk frontend).
- `.env` root dipakai compose DAN API saat jalan tanpa Docker (`DATABASE_URL` ditimpa compose).

## Gotcha yang sudah pernah menggigit
- `google-genai` baru default ke API `v1` → alias `*-latest` 404. Client dipaksa `api_version="v1beta"`.
- API Gemini menolak timeout < 10 dtk (400 "Minimum allowed deadline is 10s") → `GEMINI_MIN_TIMEOUT_MS`.
- API sengaja **1 worker** (`WEB_CONCURRENCY=1`): status circuit breaker ada di memori proses.
  Multi-worker = tiap worker belajar sendiri & `/llm/status` menipu.
- Key provider di `.env` disalin dari env Render (1 Des 2026) → lokal & produksi BERBAGI kuota
  (OpenRouter free 50 req/hari, Gemini 1 key). Gemini 3.x Flash sering 503/429.
- `docker compose restart` tidak membaca ulang `.env` → pakai `make restart` (force-recreate).
- `config/` di-mount, tapi `app/` dibakar ke image: chain yang memakai **provider baru** (kode `llm.py`
  berubah) wajib `make up` (build ulang) — `make restart` saja → API crash "Provider tidak dikenal".
- `make down` di sini memutus frontend dari DB/API; `make reset-db` menghapus data KB DAN chat web.
- Supabase free tier ter-pause setelah ~7 hari idle (produksi lama) → 502; ada `keepalive.yml`.
- Model gratis cepat berubah (1 Des 2026: 25 dari 29 model lama mati). Cek: `make llm-status`,
  `/test-provider/{provider}/{model}`, dan [riset terakhir](docs/research/2026-12-01-model-ai-gratis.md).

## Status produksi (per 3 Des 2026)
Produksi masih versi lama dan masih deploy dari **monorepo lama** `Zenidp/ai-sentuhtanahku`
(Render Root Directory `apps/api`, Vercel `apps/web`). Repo ini & repo frontend belum tersambung ke
Render/Vercel. Sebelum menyambungkan: WAJIB isi `DATABASE_URL` + `SENTA_API_KEY` di Render dan
`SENTA_API_KEY` di Vercel, kosongkan Root Directory — checklist di [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
