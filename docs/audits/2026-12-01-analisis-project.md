# Audit & Analisis Project — 1 Des 2026

Konteks: Senta direncanakan menjadi chatbot layanan pertanahan untuk masyarakat seluruh
Indonesia. Audit ini menilai kesiapan dari sisi keamanan, akurasi, skala, dan teknologi.
Status tindak lanjut tiap butir ada di [ROADMAP.md](../ROADMAP.md).

## Ringkasan
Inti RAG berfungsi, tetapi project masih **prototipe di atas template Vercel + layanan free tier**.
Prioritas: keamanan & data → akurasi jawaban → skala → versi library.

## A. Bug & celah (temuan)
| # | Temuan | Dampak | Status |
|---|---|---|---|
| 1 | API FastAPI tanpa autentikasi; `/test-provider/*` publik | Rate limit web bisa dilewati; kuota LLM bisa dihabiskan orang luar | ✅ diperbaiki (branch) |
| 2 | Retrieval hanya memakai pertanyaan terakhir, abaikan riwayat | Pertanyaan lanjutan gagal menemukan dokumen | ⬜ Fase 2 |
| 3 | `sumber` dikirim API tapi dibuang web | Warga tidak bisa cek dasar hukum | ⬜ Fase 2 |
| 4 | Instruksi sistem + pertanyaan user dalam satu teks | Rentan prompt injection | ⬜ Fase 2 |
| 5 | Fallback sekuensial 29 model, timeout 30 dtk/model | Bisa melewati batas 60 dtk web | ✅ circuit breaker + batas 45 dtk |
| 6 | RPC Supabase tanpa timeout | Worker bisa tertahan | ✅ diganti pool Postgres (timeout 10 dtk) |
| 7 | Key di-hardcode & ter-commit di repo **publik** | Kebocoran kredensial | ✅ dihapus; 👤 rotate key Supabase (masih aktif) |
| 8 | Setiap pengunjung membuat baris user guest, tanpa cleanup | Tabel User membengkak | ⬜ Fase 3 |
| 9 | Persona "bestie", emoji wajib, "belum dapet bocoran dari pusat" | Tidak pantas untuk kanal kementerian | ⬜ Fase 2 |
| 10 | Threshold 0.5 terlalu rendah ("resep nasi goreng" → 3 dokumen) | Konteks tak relevan masuk prompt | ⬜ Fase 2 |
| 11 | `google-genai` baru default API v1 → alias `*-latest` 404 | Model cadangan Gemini diam-diam mati | ✅ dipaksa v1beta |
| 12 | Cookie sesi Auth.js `secureCookie` berdasarkan NODE_ENV | Redirect loop bila deploy via http | ✅ ikut protokol request |

## B. Arsitektur yang perlu diubah
- Backend: async + httpx, streaming (Fase 3). Paket modular & konfigurasi terpusat ✅.
- Frontend: buang sisa template (model selector palsu, artifact/editor, weather, AI Gateway),
  UI masih Bahasa Inggris (`lang="en"`), `metadataBase: chat.vercel.ai` (Fase 4).
- Auth: `next-auth` v5 tidak pernah keluar dari beta; tim Auth.js bergabung ke Better Auth (Fase 4).
- Kedaulatan data: pertanyaan warga ke provider luar negeri (lihat ADR-0001 untuk keputusan & mitigasi).
  Rujukan regulasi yang perlu dikonfirmasi tim hukum/Pusdatin: UU 27/2022 (PDP), PP 71/2019, SPBE.

## C. Yang perlu ditambahkan
RAG: query rewriting, hybrid search, reranker, KB berversi (tanggal berlaku regulasi), panel
admin KB, set evaluasi. Produk: feedback 👍/👎, dashboard pertanyaan tak terjawab, tool calling
layanan BPN, WhatsApp, masking PII, disclaimer, eskalasi ke petugas. Operasional: rate limit,
semantic cache, logging terstruktur, observability, test, pentest, pemisahan env dev/staging/prod.

## D. Versi teknologi (npm/PyPI, 1 Des 2026)
| Paket | Dipakai | Terbaru |
|---|---|---|
| Next.js | 16.0.10 | 16.4.6 |
| React | 19.0.1 | 19.3.1 |
| Vercel AI SDK (`ai`) | 6.0.37 | 7.x |
| Drizzle ORM / Kit | 0.34 / 0.25 | 0.45 / 0.31 |
| Zod | 3.25 | 4.x |
| TypeScript | 5.6 | 7.0 |
| next-auth | 5.0.0-beta.25 | (stabil terakhir 4.24) · alternatif Better Auth 1.7 |
| FastAPI | ≥0.111 tanpa batas | 0.165 (sekarang dibatasi `<1`) |
| google-genai | ≥0.5 tanpa batas | 3.6 (sekarang `<4`) |
| Python | tidak dipatok | dipatok 3.12 (`.python-version`, Dockerfile) |

Upgrade patch Next/React segera (Fase 0). Upgrade major dikerjakan bersama pembersihan template.

## E. Data KB
- Produksi 121 dokumen (snapshot repo sebelumnya 120). Tambahan: "Kode Kasi Wilayah"; 2 dokumen
  Roya diperbarui. Snapshot sudah disegarkan.
- Kategori tidak konsisten: "Sengketa" vs "Sengketa dan Perkara", banyak kategori 1 dokumen.
- Tabel `bpn_documents` (target script ingest lama) kosong dan tidak dibaca API.
