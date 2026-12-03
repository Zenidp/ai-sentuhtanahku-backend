# Mengelola Knowledge Base (KB) Senta

Isi KB = tabel `bpn_knowledge_base` di database aktif. Snapshot teksnya (tanpa vektor) ada di
[`data/kb_snapshot.json`](../data/kb_snapshot.json) dan **wajib di-commit**
setiap ada perubahan, supaya ada backup dan riwayat koreksi.

## Format dokumen
File JSON berupa **list** (walau satu dokumen). Contoh: [`kb_baru.contoh.json`](../data/kb_baru.contoh.json)

```json
[
  {
    "metadata": {
      "kategori_layanan": "Peralihan Hak",
      "jenis_dokumen": "SOP",
      "referensi_hukum": "PP No. 24 Tahun 1997",
      "tags": ["balik nama", "peralihan hak", "jual beli"]
    },
    "content_to_embed": "Berapa lama proses balik nama sertifikat selesai dan bagaimana cara memantau statusnya?",
    "content": "LAMA PROSES BALIK NAMA\n\nProses balik nama ... (isi lengkap)"
  }
]
```

| Field | Wajib | Fungsi |
|---|---|---|
| `content_to_embed` | ✅ | Teks yang di-embed untuk pencarian. Tulis **seperti pertanyaan warga**. |
| `content` | ✅ | Isi yang dibaca LLM. **Baris pertama = judul** (huruf kapital) — dipakai cek duplikat. |
| `metadata.kategori_layanan` | disarankan | Tampil sebagai sumber. Default "Layanan Umum BPN". |
| `metadata.referensi_hukum` | disarankan | Tampil sebagai dasar hukum. Default "SOP Internal". |
| `metadata.jenis_dokumen`, `tags` | opsional | Pengelompokan, belum dipakai saat menjawab. |

Pakai nilai metadata yang sudah ada. Per 1 Des 2026:
- **kategori_layanan:** Peralihan Hak, Hak Tanggungan, Sentuh Tanahku, Informasi Pertanahan,
  Pemeliharaan Data, Pendaftaran Tanah, Pajak Pertanahan, Layanan Elektronik, Sengketa dan Perkara, …
- **jenis_dokumen:** Ketentuan Hukum, SOP, Informasi Umum, Syarat, Ketentuan Tarif, Ketentuan Pajak

Tips: satu dokumen = satu topik; gunakan kata-kata warga di `content_to_embed`.

## Perintah (Docker, dari root repo)
```bash
cp data/kb_baru.contoh.json data/kb_baru.json   # edit isinya
make kb-add FILE=data/kb_baru.json                 # dry-run: cek + buat embedding, tidak menyimpan
make kb-add FILE=data/kb_baru.json ARGS=--commit   # simpan (langsung aktif, tanpa deploy)
make kb-export                                     # DB → data/kb_snapshot.json → commit
```
Tanpa Docker: jalankan `python scripts/<nama>.py ...` dari root repo dengan `DATABASE_URL` di `.env`.

## Memperbaiki jawaban yang keliru
1. Cari dokumennya: `make psql` → `SELECT id, left(content, 80) FROM bpn_knowledge_base WHERE content ILIKE '%roya%';`
2. Ubah kolom `content` (tidak perlu embed ulang selama `content_to_embed` tidak berubah).
   Bila `content_to_embed` diubah, jalankan `make seed` sesudah export — baris yang berubah di-embed ulang.
3. `make kb-export` lalu commit `kb_snapshot.json`.

## Mengisi database baru (server dev, laptop baru)
`make up && make seed` — skema dibuat otomatis, 121 dokumen di-embed (±80 dtk). Aman diulang:
hanya baris baru/berubah yang di-embed. Kolom cadangan `embedding_bge` hanya diisi bila
`EMBEDDING_FALLBACK=bge` (mode darurat, ADR-0005).

## Selama produksi lama (Supabase) masih aktif
`python scripts/export_kb.py --dari-supabase` mengambil isi KB produksi via REST
(butuh `SUPABASE_URL`/`SUPABASE_KEY` di `.env`).
