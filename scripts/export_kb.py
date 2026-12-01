#!/usr/bin/env python3
"""Export knowledge base ke data/kb_snapshot.json — TANPA embedding.

Tujuan: seluruh isi KB ikut ter-versioning di git (backup + riwayat koreksi),
dan menjadi sumber `scripts/seed_kb.py` untuk mengisi database baru.

Pemakaian (dari folder apps/api, atau di container: `make kb-export`):
    python scripts/export_kb.py                  # dari DATABASE_URL (lokal/dev)
    python scripts/export_kb.py --dari-supabase  # dari Supabase produksi via REST
                                                 # (butuh SUPABASE_URL & SUPABASE_KEY)

Jalankan ulang setiap selesai mengedit isi KB, lalu commit hasilnya.
"""

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import config  # noqa: F401 — memuat apps/api/.env

OUTPUT = Path(__file__).resolve().parents[1] / "data" / "kb_snapshot.json"
PAGE_SIZE = 500


def from_database() -> list[dict]:
    from app import db
    with db.get_pool().connection() as conn:
        return conn.execute(
            "SELECT id::text AS id, metadata, content_to_embed, content "
            "FROM bpn_knowledge_base ORDER BY id").fetchall()


def from_supabase() -> list[dict]:
    base_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    key = os.getenv("SUPABASE_KEY", "").strip()
    if not base_url or not key:
        sys.exit("❌ SUPABASE_URL / SUPABASE_KEY belum diset (di .env atau environment).")
    rows, offset = [], 0
    while True:
        params = urllib.parse.urlencode({"select": "id,metadata,content_to_embed,content",
                                         "order": "id.asc", "limit": PAGE_SIZE, "offset": offset})
        req = urllib.request.Request(f"{base_url}/rest/v1/bpn_knowledge_base?{params}",
                                     headers={"apikey": key, "Authorization": f"Bearer {key}"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            page = json.loads(resp.read().decode())
        rows.extend(page)
        if len(page) < PAGE_SIZE:
            return rows
        offset += PAGE_SIZE


def main() -> None:
    p = argparse.ArgumentParser(description="Export KB ke data/kb_snapshot.json")
    p.add_argument("--dari-supabase", action="store_true", help="Ambil dari Supabase produksi.")
    args = p.parse_args()

    rows = from_supabase() if args.dari_supabase else from_database()
    # Urutan & bentuk dibuat stabil supaya diff git hanya menunjukkan perubahan nyata.
    rows = [{"id": r["id"], "metadata": r["metadata"], "content_to_embed": r["content_to_embed"],
             "content": r["content"]} for r in sorted(rows, key=lambda r: r["id"])]
    OUTPUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"✅ {len(rows)} dokumen diekspor ke {OUTPUT}")


if __name__ == "__main__":
    main()
