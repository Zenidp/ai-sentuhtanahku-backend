# Panduan Deployment

Sejak 3 Des 2026 Senta terdiri dari **dua repo** ([ADR-0006](adr/0006-pisah-repo-backend-frontend.md)):

| Repo | Isi | Docker Compose |
|---|---|---|
| `ai-sentuhtanahku-backend` (repo ini) | API FastAPI, docs, skema DB | `db` (Postgres+pgvector, database `senta_kb` + `senta_web`) + `api` |
| `ai-sentuhtanahku-frontend` | Web Next.js | `web-migrate` + `web`, menumpang network `senta-net` milik backend |

Dua jalur yang hidup berdampingan selama transisi:

| Jalur | Status | Isi |
|---|---|---|
| **A. Docker Compose** (lokal & server dev) | baru — dua repo terpisah | backend + frontend di satu mesin |
| **B. Render + Vercel + Supabase + Neon** | produksi lama — masih deploy dari monorepo `ai-sentuhtanahku` (`main`) | tetap jalan sampai disambungkan ke repo baru |

---

## A. Docker Compose (lokal / server dev)

### Prasyarat
Docker Engine + Compose v2, `make`, akses internet keluar (Gemini, OpenRouter, Groq, Cloudflare, …).
Tidak butuh GPU — tidak ada model AI di server ([ADR-0001](adr/0001-tanpa-model-ai-di-server.md)).

### Langkah — backend DULU
```bash
git clone https://github.com/Zenidp/ai-sentuhtanahku-backend.git && cd ai-sentuhtanahku-backend
cp .env.example .env
#  - POSTGRES_PASSWORD, SENTA_API_KEY → nilai acak (openssl rand -base64 32)
#  - GEMINI_API_KEYS (wajib) + kunci provider LLM lain yang dimiliki
#  - CLOUDFLARE_ACCOUNT_ID/API_TOKEN → LLM Cloudflare + embedding cadangan bge-m3
#  - DB_PORT bila 5432 sudah terpakai di mesin itu
make up        # build + jalankan db + api, membuat network senta-net
make seed      # isi KB (121 dokumen, ±80 dtk)
make health    # {"status":"ok"} + {"db":"reachable"}
make llm-status
```

### Langkah — lalu frontend
```bash
git clone https://github.com/Zenidp/ai-sentuhtanahku-frontend.git && cd ai-sentuhtanahku-frontend
cp .env.example .env
#  - AUTH_SECRET → nilai acak
#  - POSTGRES_URL → password SAMA dengan POSTGRES_PASSWORD backend
#  - SENTA_API_KEY → SAMA dengan backend
make up        # web-migrate membuat tabel web otomatis, lalu web jalan
```
Buka `http://<host>:3000` (atau `WEB_PORT` di `.env` frontend).

### Update (inilah alasan repo dipisah)
```bash
cd ai-sentuhtanahku-backend  && git pull && make up   # hanya rebuild api
cd ai-sentuhtanahku-frontend && git pull && make up   # hanya rebuild web
```
Data DB tetap di volume `senta_db-data`. `make down` di backend memutus frontend dari DB/API
(frontend tetap hidup tapi chat/login gagal sampai backend `make up` lagi).

### Yang diekspos
| Service | Repo | Port | Keterangan |
|---|---|---|---|
| web | frontend | `0.0.0.0:${WEB_PORT:-3000}` | satu-satunya yang publik |
| api | backend | `127.0.0.1:${API_PORT:-8000}` | hanya lokal (Swagger `/docs`); web memanggil via network `senta-net` |
| db | backend | `127.0.0.1:${DB_PORT:-5432}` | hanya lokal (psql/tools); web memakai `db:5432` via `senta-net` |

### Untuk server dev — sebelum dibuka ke orang lain
1. **Reverse proxy + HTTPS** (Caddy/Nginx/Traefik) di depan port web. Cookie sesi otomatis
   memakai mode secure bila proxy mengirim `X-Forwarded-Proto: https`.
2. **Backup DB** terjadwal, mis. `docker compose exec db pg_dumpall -U senta > backup.sql`
   dari folder backend (belum diotomasi — lihat ROADMAP).
3. Pastikan `.env` kedua repo hanya bisa dibaca pemilik (`chmod 600 .env`).
4. Ubah urutan model LLM: edit `config/llm_chain.toml` (repo backend) → `make restart`
   (folder `config/` di-mount ke container, tidak perlu build ulang).

### Frontend di mesin lain (opsional)
Hapus blok `networks:` di `docker-compose.yml` frontend, lalu isi `POSTGRES_URL` dan
`SENTA_API_URL` di `.env` frontend dengan alamat backend yang bisa dijangkau. Port `db` dan `api`
backend default hanya `127.0.0.1` — buka lewat jaringan privat/VPN, jangan ke internet.

### Troubleshooting
| Gejala | Cek |
|---|---|
| Frontend: `network senta-net declared as external, but could not be found` | Backend belum `make up` |
| `port is already allocated` | Ganti `DB_PORT`/`API_PORT` (backend) atau `WEB_PORT` (frontend) di `.env` |
| Chat: "mesin AI Senta lagi ada kendala (kode 502)" | Backend: `make logs` → cari `[chat]`/`[fallback]`; `make llm-status` |
| Chat: kode 401 | `SENTA_API_KEY` di `.env` frontend ≠ backend → samakan, lalu `make restart` di repo yang diubah |
| `web-migrate` gagal autentikasi | Password di `POSTGRES_URL` frontend ≠ `POSTGRES_PASSWORD` backend |
| Login/guest redirect terus | Akses lewat https tanpa proxy yang mengirim `X-Forwarded-Proto`, atau `AUTH_SECRET` berubah |
| KB kosong / jawaban "belum dapet bocoran" untuk semua | `make seed` (backend) belum dijalankan |
| `make seed` gagal embedding | Kuota/key Gemini — cek `GEMINI_API_KEYS` |
| Semua key Gemini mati lama (502 untuk pertanyaan baru) | Mode darurat: `EMBEDDING_FALLBACK=bge` di `.env` backend → `make seed` → `make restart`. Kembalikan ke `none` setelah Gemini pulih |

---

## B. Produksi lama — Render + Vercel

Saat ini Render dan Vercel masih terhubung ke **monorepo lama** `Zenidp/ai-sentuhtanahku`
(Root Directory `apps/api` dan `apps/web`, branch `main` = kode sebelum Docker).

### ⚠️ Checklist WAJIB saat memindahkan produksi ke repo baru
Branch `main` kedua repo baru sudah berisi kode baru (Postgres langsung via `DATABASE_URL`,
wajib `X-API-Key`). Begitu Render/Vercel disambungkan, kode itu langsung ter-deploy.
Kode baru **tidak lagi memakai** `SUPABASE_URL`/`SUPABASE_KEY`.

1. Render (service API) → Environment, ISI DULU sebelum ganti repo:
   - `DATABASE_URL` = connection string Supabase (Project Settings → Database → *Session pooler*,
     ganti `[YOUR-PASSWORD]`). Skema lama kompatibel; kolom baru ditambah otomatis oleh
     `scripts/seed_kb.py` / `tambah_kb.py` (atau jalankan `db/schema.sql` sekali di SQL editor).
   - `SENTA_API_KEY` = nilai acak.
   - Kunci provider tetap; `SAMBANOVA/CEREBRAS/NVIDIA/SCALEWAY/MISTRAL` boleh dibiarkan (nonaktif di chain).
2. Render → Settings: Repository → `ai-sentuhtanahku-backend`, **Root Directory dikosongkan**,
   Build `pip install -r requirements.txt`, Start `uvicorn main:app --host 0.0.0.0 --port $PORT`.
3. Vercel → Environment: `SENTA_API_KEY` (sama dengan Render). `SENTA_API_URL` boleh kosong
   (default URL Render).
4. Vercel → Settings → Git: sambungkan ke `ai-sentuhtanahku-frontend`, **Root Directory dikosongkan**,
   Framework Next.js. Env lain tetap: `AUTH_SECRET`, `POSTGRES_URL`, `REDIS_URL`/`BLOB_READ_WRITE_TOKEN` (opsional).
5. Setelah deploy: `curl https://ai-sentuhtanahku-api.onrender.com/health/db` dan uji chat di UI.
6. Arsipkan monorepo `ai-sentuhtanahku` (Settings → Archive) supaya tidak ada push yang nyasar.
   Workflow `keepalive.yml` sudah ada di repo backend ini.

### Uptime / keep-alive (selama Supabase dipakai)
- `/health/db` sengaja murah (1 baris, tanpa LLM). Workflow [keepalive.yml](../.github/workflows/keepalive.yml)
  memanggilnya tiap 3 hari (Supabase free tier pause setelah ~7 hari idle), retry 5× jeda 30 dtk.
  Selama monorepo belum diarsipkan, workflow yang sama juga jalan di sana (ping dobel tidak masalah).
- GitHub menonaktifkan scheduled workflow di repo yang 60 hari tanpa aktivitas → pasang monitor
  eksternal (mis. UptimeRobot ke `/health/db`, interval 60 menit) sebagai lapis kedua.

### Triase produksi lama saat `/api/chat` 502
| Langkah | Perintah | Artinya |
|---|---|---|
| 1 | `curl .../test-provider/gemini` | Gagal → masalah key Gemini (embedding wajib Gemini) |
| 2 | `curl .../health/db` | Gemini OK tapi ini 503 → Supabase ter-pause (REST balas HTTP 521 Cloudflare). Jalankan workflow Keep-alive manual, tunggu ±30 dtk |

Setelah produksi pindah ke repo baru, `/test-provider` butuh header `X-API-Key`.
