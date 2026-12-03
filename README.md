# 🏛️ Sentuh Tanahku AI — Senta · Backend

> Asisten virtual layanan pertanahan BPN berbasis RAG (Retrieval-Augmented Generation)

**Senta** membantu masyarakat memahami layanan pertanahan (sertifikasi tanah, hak tanggungan,
balik nama, PNBP, dan prosedur lainnya) berdasarkan dokumen SOP dan regulasi resmi BPN.

| Repo | Teknologi |
|---|---|
| **`ai-sentuhtanahku-backend`** (repo ini) | FastAPI · Postgres + pgvector · Gemini embedding · fallback chain LLM gratis |
| [`ai-sentuhtanahku-frontend`](https://github.com/Zenidp/ai-sentuhtanahku-frontend) | Next.js 16 · Auth.js · Drizzle · Tailwind |

Tidak ada model AI yang berjalan di server: embedding dan LLM dipanggil lewat API
([ADR-0001](docs/adr/0001-tanpa-model-ai-di-server.md)). Dokumentasi proyek (ROADMAP, ADR,
arsitektur) ada di repo ini: [docs/](docs/).

## 🚀 Menjalankan (Docker, disarankan)

```bash
cp .env.example .env   # isi POSTGRES_PASSWORD, SENTA_API_KEY, GEMINI_API_KEYS, ...
make up                # build & jalankan db + api (membuat network senta-net)
make seed              # isi knowledge base (121 dokumen)
```

- API (Swagger): http://localhost:8000/docs
- Daftar perintah: `make help`
- Frontend: jalankan repo `ai-sentuhtanahku-frontend` setelah backend hidup
- Deploy ke server dev: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)

**Tanpa Docker** (butuh Postgres + pgvector yang bisa diakses):

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # isi DATABASE_URL + GEMINI_API_KEYS (dimuat otomatis)
python scripts/seed_kb.py     # buat skema + isi KB dari data/kb_snapshot.json
uvicorn main:app --reload     # http://localhost:8000/docs
make test                     # pytest + ruff
```

## 📐 Arsitektur singkat

```
[Warga] → frontend (Next.js) ──X-API-Key──▶ api (FastAPI) ──▶ Postgres + pgvector
                                               │
                            ┌──────────────────┼────────────────────┐
                            ▼                  ▼                    ▼
                   Gemini embedding    bge-m3 (cadangan,     LLM gratis (fallback chain:
                   (utama)             Cloudflare)           OpenRouter, Gemini, Groq, Cloudflare…)
```

1. Pertanyaan di-embed (Gemini 768 dim; cadangan bge-m3).
2. Cari 3 dokumen KB termirip (cosine similarity > 0.5).
3. Prompt = persona Senta + riwayat + dokumen + pertanyaan.
4. Model di [`llm_chain.toml`](config/llm_chain.toml) dicoba berurutan (circuit breaker + batas 45 dtk).
5. Jawaban + daftar sumber/dasar hukum.

Detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## 🔌 Endpoint

| Method | Path | Auth | Deskripsi |
|---|---|---|---|
| `GET` | `/` | – | Status sederhana |
| `GET` | `/health` | – | Liveness (tanpa DB/LLM), dipakai Docker healthcheck |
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

## 📦 Struktur repository

```
.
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
├── data/                # kb_snapshot.json (sumber seed), contoh format KB baru
├── scripts/             # seed_kb.py, tambah_kb.py, export_kb.py; legacy/ jangan dipakai
├── tests/               # pytest (tanpa jaringan/DB)
├── infra/postgres/init/ # Script init Postgres (membuat database senta_web untuk frontend)
├── docs/                # ROADMAP, ARCHITECTURE, DEPLOYMENT, KNOWLEDGE-BASE, adr/, research/, audits/
├── .github/workflows/   # CI (pytest, ruff, docker) + keep-alive
├── docker-compose.yml   # db + api
├── Makefile             # Perintah harian (make help)
├── Dockerfile
└── .env.example
```

## 🛠️ Development

- Status & rencana: [docs/ROADMAP.md](docs/ROADMAP.md) · Keputusan: [docs/adr/](docs/adr/)
- Isi knowledge base: [docs/KNOWLEDGE-BASE.md](docs/KNOWLEDGE-BASE.md)
- Kerjakan di branch, bukan langsung di `main`

## 📄 Lisensi

[Apache License 2.0](LICENSE). Data dan dokumen SOP bersumber dari regulasi resmi BPN.
