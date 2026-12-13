# Roadmap & Status Pekerjaan

> Sumber kebenaran "apa yang sudah / sedang / akan dikerjakan". Perbarui setiap selesai
> mengerjakan sesuatu. Detail temuan: [audits/2026-12-01-analisis-project.md](audits/2026-12-01-analisis-project.md).

Legenda: ✅ selesai · 🟡 sebagian · ⬜ belum · 👤 butuh tindakan user

## Fase 0 — Keamanan darurat
- ✅ Hapus API key yang di-hardcode dari script (dipindah ke `scripts/legacy/`, pakai env) — 1 Des 2026
- ✅ Cek key yang bocor: 2 key Gemini sudah mati; **key Supabase anon masih aktif** — 1 Des 2026
- 👤 **Rotate key Supabase** (Project Settings → API → regenerate anon/service key) lalu perbarui di Render.
  Repo publik + key ini bisa menulis ke tabel KB (dipakai `tambah_kb.py` lama) → siapa pun bisa
  mengubah isi KB produksi. Sekalian aktifkan RLS: anon hanya SELECT.
- ✅ Header `X-API-Key` antara web → API (`SENTA_API_KEY`) — di branch `feat/docker-local`
- ✅ `/test-provider/*` & `/llm/status` wajib API key — di branch `feat/docker-local`
- ⬜ Upgrade patch Next.js/React (16.0.10 / 19.0.1 → patch terbaru) — perlu cek advisory

## Fase 1 — Docker full stack + Postgres lokal (branch `feat/docker-local`)
- ✅ Backend dipecah ke paket `app/` (config, db, embedding, llm, prompt, redact)
- ✅ Supabase REST → Postgres langsung (`DATABASE_URL`, psycopg) — juga kompatibel Supabase
- ✅ `db/schema.sql` idempotent + kolom `embedding_bge`, `created_at`, `updated_at`
- ✅ Embedding cadangan bge-m3 via Cloudflare — diuji live 1 Des 2026: 121 dokumen terisi; top-1 sama dengan
  Gemini 3/5 pertanyaan, dokumen relevan tetap di top-3, "resep nasi goreng" ditolak (tak ada > 0.5)
- ✅ ADR-0005: Gemini embedding acuan tunggal; bge-m3 jadi mode darurat `EMBEDDING_FALLBACK=bge` (default `none`)
- ✅ Cache embedding pertanyaan (`query_embedding_cache`, hash SHA-256, TTL 90 hari) — diuji live:
  3 variasi penulisan → 1 panggilan Gemini; dengan key Gemini palsu pertanyaan ter-cache tetap jalan
- ✅ Chain 15 → 22 model aktif (Cloudflare via endpoint OpenAI-compatible: gpt-oss-120b/20b, SEA-LION 27B,
  Llama 4 Scout, Mistral Small 3.1, Qwen 3.8, Gemma 4; OpenRouter Nemotron 3.5 Super/Lightning)
- 👤 2–4 key Gemini dari project Google BERBEDA → tambahkan ke `GEMINI_API_KEYS` (dipisah koma)
- ✅ Provider baru di kode + chain (13 Des 2026): **OVHcloud** (anonim, aktif: DeepSeek-V4.1-Flash,
  gpt-oss-120b, Llama 3.3 70B), **Z.ai** (glm-4.7/4.5-flash) & **LLM7** (glm-5.3-flash, ekor) — dilewati otomatis
  sampai key diisi. ernie-5.5 OpenRouter dinonaktifkan (404)
- 👤 Daftar & isi `ZAI_API_KEY`, `LLM7_API_KEY` di `.env` → `make restart` → uji `/test-provider/zai`, `/test-provider/llm7`
- ⬜ (Hanya bila mode bge dipakai) threshold terpisah untuk bge-m3 (skornya lebih rendah: "lama proses roya" hanya 1 dokumen tepat 0.50)
- ✅ Fallback chain pindah ke `config/llm_chain.toml`, diperbarui dgn model yang hidup 1 Des 2026
- ✅ Circuit breaker + batas waktu total 45 dtk (web memutus di 60 dtk)
- ✅ Script `seed_kb.py` (idempotent), `tambah_kb.py` & `export_kb.py` ke `DATABASE_URL`
- ✅ Snapshot KB diperbarui dari produksi: 121 dokumen
- ✅ Dockerfile API & web, `docker-compose.yml`, `Makefile`, `.env.example` root
- ✅ Web: `SENTA_API_URL`/`SENTA_API_KEY`, `output: standalone`, fix secureCookie untuk http
- ✅ Test pytest API (8 test) + ruff bersih
- ✅ Verifikasi: hasil vector search lokal = produksi (7/8 identik, 1 beda peringkat ke-3 nyaris seri)
- ✅ Verifikasi end-to-end `make up` (1 Des 2026): guest login → chat via web → API → jawaban ±7 dtk,
  pesan tersimpan di `senta_web`; request tanpa `X-API-Key` ditolak 401
- ✅ Fix: `google-genai` baru default API v1 → alias `gemini-flash-lite-latest` 404; dipaksa `v1beta`
- ✅ Fix 502 saat uji user (1 Des 2026): Gemini 3.x Flash 503/menggantung menghabiskan jatah 45 dtk
  sebelum model sehat dicoba. Perbaikan: timeout per model 20 dtk & maks ½ sisa waktu, backoff
  bertingkat (30 dtk → 10 mnt), retry internal SDK dimatikan, timeout Gemini min. 10 dtk, API 1 worker.
  Uji ulang: 5/5 chat berhasil (dingin 35 dtk, berikutnya 2–5 dtk)
- ⬜ Status circuit breaker di penyimpanan bersama (Postgres) agar API bisa >1 worker
- ✅ Kunci provider disalin dari env Render ke `.env` root (1 Des 2026). Uji: Groq gpt-oss-120b menjawab ±2 dtk
- 👤 Buat key TERPISAH untuk dev (Gemini/OpenRouter/Groq) — saat ini lokal & produksi berbagi kuota yang sama,
  dan Gemini hanya 1 key di keduanya (titik mati tunggal embedding)
- ⬜ CI: jalankan pytest + build image Docker
- ⬜ Deploy ke server dev (lihat [DEPLOYMENT.md](DEPLOYMENT.md)) — perlu reverse proxy + HTTPS
- ✅ Repo dipisah: `ai-sentuhtanahku-backend` + `ai-sentuhtanahku-frontend`, Docker Compose
  masing-masing, DB hanya di backend (network `senta-net`) — 3 Des 2026, [ADR-0006](adr/0006-pisah-repo-backend-frontend.md)
- 👤 Pindahkan Render & Vercel ke repo baru (checklist di [DEPLOYMENT.md](DEPLOYMENT.md#b-produksi-lama--render--vercel)),
  lalu arsipkan monorepo `ai-sentuhtanahku`

## Fase 2 — Akurasi jawaban
- ⬜ Query rewriting dari riwayat (pertanyaan lanjutan "biayanya berapa?" saat ini gagal retrieval)
- ⬜ Naikkan/kalibrasi threshold (0.5 terlalu rendah: "resep nasi goreng" dapat 3 dokumen > 0.52)
- ⬜ Hybrid search (vektor + full-text Postgres) untuk istilah persis ("PP 24/1997 Pasal 57")
- ⬜ Tampilkan `sumber` di UI (API sudah kirim, web membuang)
- ⬜ Pisahkan system prompt & pertanyaan user (mitigasi prompt injection)
- ✅ Persona sopan semi-formal, sapaan "Kak", emoji secukupnya, istilah resmi wajib utuh (13 Des 2026);
  pesan error & sambutan web ikut disesuaikan
- ⬜ Set evaluasi ±50–200 pertanyaan + skrip penilai; pakai juga untuk mengurutkan chain
- ⬜ Health check terjadwal chain + laporan model hidup/mati
- ⬜ Adaptor Cloudflare `gpt-oss-120b` (format respons beda)
- ⬜ Ingest PDF/TXT ke tabel KB yang benar (pengganti `scripts/legacy/ingest_*`)
- ⬜ Metadata KB: rapikan kategori ganda ("Sengketa" vs "Sengketa dan Perkara"), tanggal berlaku regulasi

## Fase 3 — Skala nasional
- ⬜ Async (httpx) + streaming jawaban token-per-token
- ⬜ Semantic cache untuk pertanyaan berulang
- ⬜ Rate limit per IP di API
- ⬜ Logging terstruktur + observability (mis. Langfuse self-host) + uptime monitor
- ⬜ Masking data pribadi (NIK, no HP) sebelum dikirim ke LLM & disimpan
- ⬜ Pembersihan user guest (1 baris per pengunjung, tanpa cleanup)

## Fase 4 — Produk
- ⬜ UI Bahasa Indonesia (`lang="id"`, teks template Inggris), `metadataBase` bukan chat.vercel.ai
- ⬜ Buang sisa template: model selector palsu, artifact/editor, weather, AI Gateway
- ⬜ Upgrade major: AI SDK 7, Zod 4, TS 7, Drizzle 0.45; auth → Better Auth / SSO
- ⬜ Feedback 👍/👎 (pakai ulang tabel Vote) + dashboard pertanyaan tak terjawab
- ⬜ Panel admin KB, disclaimer hukum, eskalasi ke petugas
- ⬜ Kanal WhatsApp; tool calling layanan BPN (cek berkas, kantor terdekat, simulasi PNBP)
