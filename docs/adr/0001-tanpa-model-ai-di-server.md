# ADR-0001: Tidak ada model AI di server; semua AI lewat API gratis

- Status: **Diterima** — 1 Des 2026
- Pemutus: pemilik project

## Konteks
Senta akan dipakai masyarakat seluruh Indonesia. Pilihan menjalankan model sendiri
(Ollama/TEI untuk embedding atau LLM) sempat diusulkan demi kedaulatan data dan
ketersediaan. Server dev yang tersedia tidak dimaksudkan menanggung beban inferensi AI.

## Keputusan
- Server hanya menjalankan Postgres, API (FastAPI), dan web (Next.js).
- Embedding: Gemini `gemini-embedding-001` lewat API (lihat ADR-0003).
- Jawaban: model LLM **gratis** dari berbagai provider, fallback chain urut terbaik → terendah
  (lihat ADR-0004).
- Patokan: budget seminimal mungkin dengan performa tetap bagus.

## Konsekuensi
- ➕ Beban server ringan; biaya nol untuk inferensi.
- ➖ Bergantung pada ketersediaan & kebijakan free tier pihak ketiga yang cepat berubah
  (1 Des 2026: 25 dari 29 model chain lama sudah mati) → wajib dipantau (`/llm/status`).
- ➖ Pertanyaan warga dikirim ke provider luar negeri; free tier sebagian boleh memakai data
  untuk pelatihan. Mitigasi yang direncanakan: masking data pribadi (Fase 3) dan
  menghindari provider berlisensi non-komersial.
- Usulan model lokal/self-host **tidak** diajukan lagi kecuali keputusan ini diganti ADR baru.
