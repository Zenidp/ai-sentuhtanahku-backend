# Script lama (legacy) — JANGAN dipakai untuk KB baru

Disimpan hanya sebagai referensi riwayat. Semua script di sini:

- menulis ke **Supabase lewat REST** (bukan `DATABASE_URL`), dan sebagian ke tabel
  `bpn_documents` yang **tidak dibaca** oleh API (kosong di produksi);
- dulu berisi API key yang di-hardcode — sudah diganti `os.getenv(...)` pada
  Des 2026. Key lama yang sempat ter-commit sudah dicek: kedua key Gemini sudah
  tidak aktif, key Supabase **masih aktif** (lihat docs/ROADMAP.md Fase 0).

| Script | Fungsi dulu |
|---|---|
| `ingest_json.py` | Inject `data/data_bpn.json` (menggandakan 20 dokumen bila dijalankan ulang) |
| `ingest_pdf.py`, `ingest_pdf_mulai_dari.py` | Potong PDF jadi chunk → `bpn_documents` |
| `ingest_txt.py` | Potong TXT jadi chunk → `bpn_documents` |
| `inject_data.py` | Inject data manual → `bpn_documents` |
| `demo_streamlit.py` | UI demo lama (butuh `pip install streamlit`) |

Pengganti yang benar: `scripts/tambah_kb.py`, `scripts/seed_kb.py`,
`scripts/export_kb.py` — lihat [docs/KNOWLEDGE-BASE.md](../../../../docs/KNOWLEDGE-BASE.md).
Ingest dokumen PDF/TXT ke tabel KB yang benar direncanakan di Fase 2 roadmap.
