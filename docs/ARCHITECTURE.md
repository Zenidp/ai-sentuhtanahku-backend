# Arsitektur Senta

## Komponen

```
                 ┌──────────────────────── server (Docker Compose) ───────────────────────┐
[Warga]──HTTP──▶ │ web (Next.js :3000) ──X-API-Key──▶ api (FastAPI :8000) ──▶ db (Postgres │
                 │   user/chat/pesan ─────────────────────────────────────────▶  + pgvector)│
                 └───────────────────────────────────────┬──────────────────────────────────┘
                                                         │ HTTPS (semua AI di luar server)
                          ┌──────────────────────────────┼───────────────────────────────┐
                          ▼                              ▼                               ▼
                 Gemini embedding-001          Cloudflare bge-m3              LLM gratis (chain):
                 (utama, 768 dim)              (cadangan, 1024 dim)           OpenRouter, Gemini, Groq,
                                                                              Cloudflare, ...
```

| Service | Repo | Isi | Database |
|---|---|---|---|
| `web` | `ai-sentuhtanahku-frontend` | UI chat, login/guest (Auth.js), riwayat chat | `senta_web` (Drizzle: User, Chat, Message, Vote, ...) |
| `api` | `ai-sentuhtanahku-backend` | RAG: embedding → cari dokumen → prompt → LLM | `senta_kb` (`bpn_knowledge_base`, `query_embedding_cache`) |
| `db` | `ai-sentuhtanahku-backend` | Postgres 17 + pgvector, satu instance dua database | volume `senta_db-data` |

Dua repo, dua `docker-compose.yml` ([ADR-0006](adr/0006-pisah-repo-backend-frontend.md)).
Compose backend membuat network `senta-net`; compose frontend bergabung ke sana untuk
menjangkau `db` dan `api`.

Web **tidak memanggil AI sama sekali** — ia hanya meneruskan pertanyaan ke API lalu
menyimpan jawaban. Model selector/AI Gateway di web adalah sisa template (Fase 4).

## Alur satu pertanyaan (`POST /api/chat`)

1. **Embedding** (`app/embedding.py`, ADR-0005) — cek **cache** `query_embedding_cache` dulu
   (hash pertanyaan ternormalisasi); bila tidak ada → Gemini `gemini-embedding-001` 768 dim lintas
   beberapa `GEMINI_API_KEYS`, lalu disimpan ke cache. Mode darurat `EMBEDDING_FALLBACK=bge`:
   bila Gemini gagal → bge-m3 1024 dim (kolom `embedding_bge`). Default `none`.
2. **Vector search** (`app/db.py`) — cosine similarity di kolom yang sesuai, ambil top 3
   dengan similarity > 0.5 (`RAG_MATCH_COUNT`, `RAG_MATCH_THRESHOLD`). Exact scan (tanpa index)
   — cukup cepat & paling akurat untuk ribuan baris.
3. **Prompt** (`app/prompt.py`) — persona Senta + 4 giliran riwayat terakhir + 3 dokumen
   (dengan kategori & dasar hukum) + pertanyaan.
4. **LLM** (`app/llm.py`) — model di `config/llm_chain.toml` dicoba berurutan:
   - dilewati bila key provider tidak ada;
   - **circuit breaker**: model yang gagal diistirahatkan (401/402/403/404/410 → 30 menit,
     429 → 60 dtk, lainnya → 30 dtk), dicoba lagi hanya bila semua model sehat gagal;
   - **batas waktu total** 45 dtk (`LLM_TOTAL_TIMEOUT`) karena web memutus di 60 dtk.
5. Respons: `{jawaban, sumber[], provider, model_used}`.

Kenapa ada kolom `embedding_bge`: vektor dari model berbeda tidak bisa dibandingkan, jadi mode
darurat bge-m3 hanya bisa jalan bila setiap dokumen punya vektor bge-m3 (`make seed` mengisinya).

## Keamanan
- API menolak `/api/chat`, `/llm/status`, `/test-provider/*` tanpa `X-API-Key` yang cocok
  (`SENTA_API_KEY`). Health endpoint terbuka.
- Port API & DB di Compose hanya di-bind ke `127.0.0.1`; yang publik hanya web.
- `app/redact.py` menyensor key/token/password dari log dan pesan error.

## Data
- Sumber kebenaran isi KB: tabel `bpn_knowledge_base` di DB yang aktif.
  Snapshot teks (tanpa vektor) di-commit ke `data/kb_snapshot.json` dan menjadi
  sumber `make seed`. Detail: [KNOWLEDGE-BASE.md](KNOWLEDGE-BASE.md).
- Skema: [db/schema.sql](../db/schema.sql).

## Lingkungan
| | Lokal / server dev (baru) | Produksi lama (sampai merge) |
|---|---|---|
| API | container `api` | Render (free tier) |
| Web | container `web` | Vercel |
| DB KB | container `db` → `senta_kb` | Supabase (REST) |
| DB web | container `db` → `senta_web` | Neon |
| Redis | tidak dipakai | opsional (resumable stream, praktis tak berguna) |
