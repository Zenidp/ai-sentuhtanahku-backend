#!/usr/bin/env python3
"""Tambah dokumen baru ke knowledge base (tabel bpn_knowledge_base).

Pemakaian (dari folder apps/api, atau di container: `make kb-add FILE=...`):
    python scripts/tambah_kb.py data/kb_baru.json            # dry-run: cek saja, tidak menulis
    python scripts/tambah_kb.py data/kb_baru.json --commit   # betulan menyimpan

Format file: lihat data/kb_baru.contoh.json dan docs/KNOWLEDGE-BASE.md.
Target database = DATABASE_URL (lokal/Docker, server dev, atau Supabase).

Setelah --commit, jalankan `python scripts/export_kb.py` lalu commit
data/kb_snapshot.json supaya perubahan KB tercatat di git.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from psycopg.types.json import Jsonb

from app import db, embedding

WAJIB = ("content", "content_to_embed")


def judul(doc: dict) -> str:
    return doc["content"].strip().split("\n")[0][:60]


def main() -> int:
    p = argparse.ArgumentParser(description="Tambah dokumen ke knowledge base BPN.")
    p.add_argument("file", type=Path, help="File JSON berisi list dokumen baru.")
    p.add_argument("--commit", action="store_true",
                   help="Betulan simpan ke database. Tanpa ini, hanya dry-run.")
    p.add_argument("--izinkan-duplikat", action="store_true",
                   help="Tetap simpan walau judul serupa sudah ada.")
    args = p.parse_args()

    dokumen = json.loads(args.file.read_text(encoding="utf-8"))
    if not isinstance(dokumen, list):
        sys.exit("File JSON harus berupa list [ {...}, {...} ].")

    # Validasi SEMUA dokumen dulu sebelum menyentuh jaringan.
    for i, d in enumerate(dokumen, start=1):
        hilang = [k for k in WAJIB if not str(d.get(k, "")).strip()]
        if hilang:
            sys.exit(f"Dokumen #{i}: field wajib kosong -> {', '.join(hilang)}")
        if not isinstance(d.get("metadata", {}), dict):
            sys.exit(f"Dokumen #{i}: 'metadata' harus objek JSON.")

    use_bge = embedding.bge_enabled()
    print(f"Mode   : {'COMMIT (menulis ke database)' if args.commit else 'DRY-RUN (tidak menulis)'}")
    print(f"File   : {args.file} — {len(dokumen)} dokumen")
    print(f"Embed  : Gemini{' + bge-m3 (Cloudflare)' if use_bge else ''}\n")

    db.apply_schema()
    berhasil = dilewati = 0
    for i, d in enumerate(dokumen, start=1):
        print(f"[{i}/{len(dokumen)}] {judul(d)}")
        with db.get_pool().connection() as conn:
            n = conn.execute("SELECT count(*) AS n FROM bpn_knowledge_base WHERE content ILIKE %s",
                             (f"%{judul(d)}%",)).fetchone()["n"]
        if n and not args.izinkan_duplikat:
            print(f"   ⏭️  DILEWATI — {n} baris dengan judul serupa sudah ada "
                  "(pakai --izinkan-duplikat kalau disengaja)")
            dilewati += 1
            continue

        emb = embedding.embed_gemini(d["content_to_embed"])
        bge = embedding.embed_bge([d["content_to_embed"]])[0] if use_bge else None
        print(f"   ✓ embedding dibuat ({len(emb)} dim{', + bge-m3' if bge else ''})")
        if not args.commit:
            print("   ○ dry-run — tidak disimpan\n")
            continue

        with db.get_pool().connection() as conn:
            conn.execute(
                "INSERT INTO bpn_knowledge_base (content, content_to_embed, metadata, embedding, "
                "embedding_bge) VALUES (%s, %s, %s, %s::vector, %s::vector)",
                (d["content"], d["content_to_embed"], Jsonb(d.get("metadata") or {}),
                 db.to_pgvector(emb), db.to_pgvector(bge) if bge else None),
            )
        print("   ✅ tersimpan\n")
        berhasil += 1

    print("-" * 55)
    if args.commit:
        print(f"Selesai. {berhasil} tersimpan, {dilewati} dilewati. Efeknya langsung, tanpa deploy.")
        print("Jangan lupa: python scripts/export_kb.py → commit data/kb_snapshot.json")
    else:
        print(f"Dry-run selesai. {dilewati} akan dilewati (duplikat). "
              "Kalau sudah benar, ulangi dengan --commit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
