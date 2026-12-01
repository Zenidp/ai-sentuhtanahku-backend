#!/usr/bin/env python3
"""Isi/selaraskan tabel knowledge base dari file snapshot JSON.

Pemakaian (dari folder apps/api, atau di container: `make seed`):
    python scripts/seed_kb.py                          # pakai data/kb_snapshot.json
    python scripts/seed_kb.py --file data/lain.json
    python scripts/seed_kb.py --reembed                # paksa embed ulang semua baris
    python scripts/seed_kb.py --prune                  # hapus baris DB yang tidak ada di file

Sifatnya idempotent (upsert berdasarkan `id`):
  - Baris baru / `content_to_embed` berubah / embedding kosong → di-embed.
  - Baris yang tidak berubah → embedding lama dipakai (tidak buang kuota).
  - Kolom cadangan `embedding_bge` (bge-m3 via Cloudflare) hanya diisi bila
    EMBEDDING_FALLBACK=bge dan kredensial Cloudflare tersedia (ADR-0005).
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from psycopg.types.json import Jsonb

from app import db, embedding

DEFAULT_FILE = Path(__file__).resolve().parents[1] / "data" / "kb_snapshot.json"
BGE_BATCH = 20


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--file", type=Path, default=DEFAULT_FILE)
    p.add_argument("--reembed", action="store_true", help="Embed ulang semua baris.")
    p.add_argument("--prune", action="store_true", help="Hapus baris yang tidak ada di file.")
    args = p.parse_args()

    rows = json.loads(args.file.read_text(encoding="utf-8"))
    print(f"📄 {args.file.name}: {len(rows)} dokumen")

    db.apply_schema()
    with db.get_pool().connection() as conn:
        existing = {
            r["id"]: r for r in conn.execute(
                "SELECT id::text, content_to_embed, embedding IS NOT NULL AS has_emb, "
                "embedding_bge IS NOT NULL AS has_bge FROM bpn_knowledge_base").fetchall()
        }

    use_bge = embedding.bge_enabled()
    if not use_bge:
        print("ℹ️  Cadangan bge-m3 nonaktif (EMBEDDING_FALLBACK=none) — kolom embedding_bge dilewati.")

    gemini_todo, bge_todo = [], []
    for r in rows:
        old = existing.get(r["id"])
        changed = args.reembed or old is None or old["content_to_embed"] != r["content_to_embed"]
        if changed or not old["has_emb"]:
            gemini_todo.append(r)
        if use_bge and (changed or not old["has_bge"]):
            bge_todo.append(r)

    vectors: dict[str, dict] = {}
    for i, r in enumerate(gemini_todo, start=1):
        vectors.setdefault(r["id"], {})["embedding"] = embedding.embed_gemini(r["content_to_embed"])
        if i % 20 == 0 or i == len(gemini_todo):
            print(f"   🧠 Gemini {i}/{len(gemini_todo)}", flush=True)
        time.sleep(0.2)  # ramah rate limit free tier
    for start in range(0, len(bge_todo), BGE_BATCH):
        batch = bge_todo[start:start + BGE_BATCH]
        for r, vec in zip(batch, embedding.embed_bge([r["content_to_embed"] for r in batch]),
                          strict=True):
            vectors.setdefault(r["id"], {})["embedding_bge"] = vec
        print(f"   🧠 bge-m3 {min(start + BGE_BATCH, len(bge_todo))}/{len(bge_todo)}", flush=True)

    with db.get_pool().connection() as conn:
        for r in rows:
            v = vectors.get(r["id"], {})
            conn.execute(
                """
                INSERT INTO bpn_knowledge_base
                       (id, content, content_to_embed, metadata, embedding, embedding_bge)
                VALUES (%(id)s, %(content)s, %(cte)s, %(meta)s, %(emb)s::vector, %(bge)s::vector)
                ON CONFLICT (id) DO UPDATE SET
                       content          = EXCLUDED.content,
                       content_to_embed = EXCLUDED.content_to_embed,
                       metadata         = EXCLUDED.metadata,
                       embedding        = COALESCE(EXCLUDED.embedding, bpn_knowledge_base.embedding),
                       embedding_bge    = COALESCE(EXCLUDED.embedding_bge, bpn_knowledge_base.embedding_bge),
                       updated_at       = now()
                """,
                {"id": r["id"], "content": r["content"], "cte": r["content_to_embed"],
                 "meta": Jsonb(r.get("metadata") or {}),
                 "emb": db.to_pgvector(v["embedding"]) if "embedding" in v else None,
                 "bge": db.to_pgvector(v["embedding_bge"]) if "embedding_bge" in v else None},
            )
        pruned = 0
        if args.prune:
            ids = [r["id"] for r in rows]
            pruned = conn.execute("DELETE FROM bpn_knowledge_base WHERE NOT (id::text = ANY(%s))",
                                  (ids,)).rowcount
        total = conn.execute("SELECT count(*) AS n FROM bpn_knowledge_base").fetchone()["n"]

    print(f"✅ Selesai. Upsert {len(rows)} baris · embed Gemini {len(gemini_todo)} · "
          f"bge-m3 {len(bge_todo)} · dihapus {pruned} · total di DB {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
