# ADR-0004: Fallback chain LLM gratis di file konfigurasi + circuit breaker

- Status: **Diterima** — 1 Des 2026

## Konteks
Chain lama di-hardcode di `main.py` (29 model, 9 provider). Uji live 1 Des 2026: hanya 4 yang
hidup; produksi menjawab dengan model urutan ke-15 setelah 14 kegagalan berturut-turut.
Ketersediaan model gratis berubah mingguan.

## Keputusan
- Urutan model di `config/llm_chain.toml`; mengubahnya tidak perlu menyentuh kode
  (cukup restart container). Model mati di-set `enabled = false` + alasan, tidak dihapus.
- Semua provider OpenAI-compatible memakai satu fungsi; Gemini & Cloudflare punya adaptor sendiri.
  SDK `groq` dan `cerebras-cloud-sdk` dihapus dari dependensi.
- Circuit breaker in-memory: model gagal diistirahatkan sesuai jenis error; tetap diberi
  kesempatan kedua bila semua model sehat gagal.
- Batas waktu total 45 dtk per pertanyaan.
- Endpoint `/llm/status` untuk melihat chain & status istirahat.

## Konsekuensi
- ➕ Request tidak lagi membuang waktu ke model yang jelas mati.
- ➖ Status circuit breaker per proses worker → API dijalankan 1 worker (threadpool tetap melayani
  request paralel). Untuk >1 worker, status perlu dipindah ke Postgres (ROADMAP).
- Revisi 1 Des 2026 (setelah 502 saat uji): backoff bertingkat untuk kegagalan berulang, jatah
  per model maks. 20 dtk dan maks. separuh sisa waktu, retry internal SDK Gemini dimatikan.
- Urutan "terbaik" saat ini berdasarkan ukuran/generasi model; rencana Fase 2: urutkan
  berdasarkan skor set evaluasi pertanyaan KB.
