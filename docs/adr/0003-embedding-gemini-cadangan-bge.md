# ADR-0003: Embedding Gemini + cadangan bge-m3 via Cloudflare

- Status: **Sebagian digantikan oleh [ADR-0005](0005-gemini-embedding-acuan-tunggal.md)** — 1 Des 2026
  (bge-m3 tetap ada, tapi default MATI; Gemini jadi acuan tunggal + cache)

## Konteks
Embedding pertanyaan adalah langkah wajib; bila gagal, seluruh chat gagal (sudah dua kali
menjadi penyebab 502 di produksi). Berbeda dengan LLM, embedding tidak bisa di-fallback ke
model lain begitu saja: vektor dari model berbeda tidak bisa dibandingkan.

## Keputusan
- Utama tetap **Gemini `gemini-embedding-001`, 768 dim**, dengan rotasi beberapa API key.
  Kualitas bahasa Indonesia sangat baik dan gratis.
- Cadangan **bge-m3 (1024 dim) via Cloudflare Workers AI** (`@cf/baai/bge-m3`) — provider
  berbeda (bukan Google), dokumentasi resmi menyebut zero data retention, harga sangat murah
  sehingga masuk jatah gratis harian.
- Setiap dokumen KB menyimpan dua vektor: kolom `embedding` dan `embedding_bge`.
  `embed_query()` mengembalikan vektor + nama kolom pasangannya.
- NVIDIA bge-m3 dicoret: seluruh API NVIDIA NIM membalas 410 pada 1 Des 2026.

## Konsekuensi
- ➕ Senta hanya mati bila Google **dan** Cloudflare gagal bersamaan.
- ➖ Kolom cadangan baru terisi setelah `CLOUDFLARE_ACCOUNT_ID`/`CLOUDFLARE_API_TOKEN`
  diisi lalu `make seed` dijalankan ulang. Diuji live 1 Des 2026: 121 dokumen terisi, kualitas
  pencarian setara untuk dokumen teratas; skor similarity bge-m3 lebih rendah dari Gemini →
  threshold perlu dikalibrasi terpisah.
- Catatan: `gemini-embedding-2` juga tersedia (768 dim) — kandidat upgrade, tapi butuh embed
  ulang seluruh KB dan uji kualitas dulu.
