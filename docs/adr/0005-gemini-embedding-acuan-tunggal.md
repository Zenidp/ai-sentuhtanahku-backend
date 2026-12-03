# ADR-0005: Gemini sebagai embedding acuan tunggal + cache; bge-m3 opsional (default mati)

- Status: **Diterima** — 1 Des 2026
- Menggantikan sebagian: [ADR-0003](0003-embedding-gemini-cadangan-bge.md) (cadangan bge-m3 tidak lagi aktif otomatis)

## Konteks
ADR-0003 menjalankan bge-m3 (Cloudflare) sebagai cadangan otomatis. Pemilik project ingin satu
model embedding saja supaya penyesuaian format KB, kalibrasi threshold, dan evaluasi cukup
dioptimalkan untuk satu model. Uji 1 Des 2026 juga menunjukkan skala similarity bge-m3 berbeda
(lebih rendah), sehingga dua model = dua kalibrasi. Di sisi lain, embedding Gemini pernah menjadi
penyebab 502 total (4 Agu 2026, project Google diblokir) dan saat ini hanya ada 1 key.

## Keputusan
1. **Gemini `gemini-embedding-001` (768) = satu-satunya acuan** untuk kalibrasi, evaluasi, dan desain KB.
2. **Ketahanan Gemini diperkuat** dengan 3–5 key dari **project Google yang berbeda** (blokir terjadi
   per project). 👤 Disiapkan pemilik project.
3. **Cache embedding pertanyaan** di tabel `query_embedding_cache` (kunci = model + SHA-256 pertanyaan
   ternormalisasi; teks pertanyaan TIDAK disimpan demi privasi). Hemat kuota, dan pertanyaan yang
   pernah ditanyakan tetap terjawab saat Gemini down. Entri tak terpakai > 90 hari dibersihkan.
   Bisa dimatikan: `EMBEDDING_CACHE=false`.
4. **bge-m3 tetap ada di kode, default MATI** (`EMBEDDING_FALLBACK=none`). Prosedur darurat bila Gemini
   mati lama: `EMBEDDING_FALLBACK=bge` → `make seed` (±1 menit, isi kolom `embedding_bge`) → `make restart`.
5. Penambahan ketahanan dilakukan di sisi **LLM**: fallback chain diperbanyak (22 model aktif dari
   OpenRouter, Gemini, Groq, Cloudflare — lihat `config/llm_chain.toml`).

## Konsekuensi
- ➕ Satu acuan kualitas; upgrade ke `gemini-embedding-2` cukup embed ulang satu kolom.
- ➕ Diuji live: 3 variasi penulisan pertanyaan yang sama → 1 panggilan Gemini; dengan key Gemini
  palsu, pertanyaan yang sudah di-cache tetap mendapat vektor.
- ➖ Pertanyaan **baru** tetap gagal bila semua key Gemini mati (sampai mode darurat bge diaktifkan).
- ➖ Kolom `embedding_bge` bisa basi bila KB berubah saat mode `none` — wajib `make seed` saat
  mengaktifkan mode darurat (sudah tertulis di prosedur).
