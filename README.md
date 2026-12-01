# Senta API — Backend (FastAPI)

Backend RAG untuk **Senta (Sentuh Tanahku AI)**: menerima pertanyaan, membuat embedding
(Gemini, cadangan bge-m3 via Cloudflare), mencari dokumen relevan di Postgres + pgvector,
lalu menghasilkan jawaban lewat fallback chain model LLM gratis. **Tidak ada model AI yang
berjalan di server** — semuanya lewat API.

Alur lengkap: [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md)

## Menjalankan

**Cara utama — Docker (dari root repo):** `make up && make seed` → lihat [README root](../../README.md).

**Tanpa Docker** (butuh Postgres + pgvector yang bisa diakses):

```bash
cd apps/api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # isi DATABASE_URL + GEMINI_API_KEYS (dimuat otomatis)
python scripts/seed_kb.py     # buat skema + isi KB dari data/kb_snapshot.json
uvicorn main:app --reload     # http://localhost:8000/docs
pytest && ruff check .        # test + lint
```

## Endpoint

| Method | Path | Auth | Deskripsi |
|---|---|---|---|
| `GET` | `/` | – | Status sederhana |
| `GET` | `/health` | – | Liveness (tanpa DB/LLM) — Docker healthcheck |
| `GET` | `/health/db` | – | Ping murah ke database (uptime monitor) |
| `POST` | `/api/chat` | `X-API-Key` | Chat utama (RAG) |
| `GET` | `/llm/status` | `X-API-Key` | Chain aktif + status circuit breaker |
| `GET` | `/test-provider/{provider}` | `X-API-Key` | Uji model-model satu provider (urutan chain) |
| `GET` | `/test-provider/{provider}/{model}` | `X-API-Key` | Uji satu model spesifik |

`X-API-Key` wajib bila env `SENTA_API_KEY` diisi (selalu di Docker). Contoh:

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" -H "X-API-Key: $SENTA_API_KEY" \
  -d '{"pesan": "Apa itu hak tanggungan?", "session_id": "demo", "riwayat": []}'
```

## Struktur

```
apps/api/
├── main.py              # Entry point (shim) → app.main:app — Start Command Render tetap sama
├── app/
│   ├── main.py          # Route FastAPI + auth X-API-Key
│   ├── config.py        # SEMUA env var dibaca di sini (+ auto-load .env)
│   ├── db.py            # Pool Postgres, vector search, apply schema
│   ├── embedding.py     # Gemini (utama) → bge-m3 Cloudflare (cadangan)
│   ├── llm.py           # Provider, fallback chain, circuit breaker, batas waktu
│   ├── prompt.py        # Persona Senta + penyusun prompt
│   └── redact.py        # Sensor API key/password dari log & error
├── config/llm_chain.toml  # URUTAN MODEL LLM — edit di sini, bukan di kode
├── db/schema.sql        # Skema KB (idempotent; juga aman untuk tabel Supabase lama)
├── data/
│   ├── kb_snapshot.json     # Snapshot LENGKAP KB (sumber seed, tanpa embedding)
│   ├── kb_baru.contoh.json  # Contoh format dokumen KB baru
│   └── data_bpn.json        # Dataset awal (historis)
├── scripts/
│   ├── seed_kb.py       # Isi/selaraskan DB dari snapshot (idempotent)
│   ├── tambah_kb.py     # Tambah dokumen baru (dry-run default)
│   ├── export_kb.py     # DB → data/kb_snapshot.json (atau --dari-supabase)
│   ├── set_render_gemini_keys.py  # Set GEMINI_API_KEYS di Render via API
│   └── legacy/          # Script lama — jangan dipakai (lihat README di dalamnya)
├── tests/               # pytest (tanpa jaringan/DB)
├── Dockerfile
└── pyproject.toml       # Konfigurasi pytest & ruff
```

Pengelolaan isi KB: [docs/KNOWLEDGE-BASE.md](../../docs/KNOWLEDGE-BASE.md) ·
Mengubah daftar model: [config/llm_chain.toml](config/llm_chain.toml)
