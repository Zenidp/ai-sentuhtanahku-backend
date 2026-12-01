"""Akses Postgres + pgvector (knowledge base Senta).

Menggantikan REST API Supabase (PostgREST). Karena Supabase juga Postgres,
modul yang sama jalan di Postgres lokal/Docker maupun Supabase — cukup ganti
DATABASE_URL.
"""

import json
import logging
import random
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app import config

log = logging.getLogger(__name__)

SCHEMA_FILE = config.API_DIR / "db" / "schema.sql"
TABLE = "bpn_knowledge_base"

# Kolom vektor yang sah — nama kolom tidak bisa dijadikan parameter SQL,
# jadi wajib lewat whitelist ini agar aman dari injeksi.
VECTOR_COLUMNS = {"embedding": 768, "embedding_bge": 1024}

_pool: ConnectionPool | None = None


def get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        if not config.DATABASE_URL:
            raise RuntimeError("DATABASE_URL belum diset.")
        _pool = ConnectionPool(
            config.DATABASE_URL,
            min_size=1,
            max_size=10,
            open=True,
            timeout=10,
            # prepare_threshold=None → aman di belakang PgBouncer/Supavisor
            # (mode transaction tidak mendukung prepared statement).
            kwargs={"prepare_threshold": None, "row_factory": dict_row},
        )
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def to_pgvector(values: list[float]) -> str:
    """Format literal pgvector: '[0.1,0.2,...]'."""
    return "[" + ",".join(repr(float(v)) for v in values) + "]"


def ping() -> int:
    """Query murah untuk health check. Return jumlah baris yang terlihat (0/1)."""
    with get_pool().connection() as conn:
        rows = conn.execute(f"SELECT id FROM {TABLE} LIMIT 1").fetchall()
    return len(rows)


def search(vector: list[float], column: str = "embedding",
           threshold: float | None = None, limit: int | None = None) -> list[dict]:
    """Cari dokumen KB paling mirip (cosine similarity), setara RPC lama
    `match_bpn_knowledge` di Supabase.

    Untuk KB berukuran ribuan baris, exact scan seperti ini lebih akurat dan
    cukup cepat; index HNSW baru perlu kalau sudah puluhan ribu baris.
    """
    if column not in VECTOR_COLUMNS:
        raise ValueError(f"Kolom vektor tidak dikenal: {column}")
    threshold = config.RAG_MATCH_THRESHOLD if threshold is None else threshold
    limit = config.RAG_MATCH_COUNT if limit is None else limit
    dim = VECTOR_COLUMNS[column]
    sql = f"""
        SELECT id::text, content, content_to_embed, metadata,
               1 - ({column} <=> %(v)s::vector({dim})) AS similarity
          FROM {TABLE}
         WHERE {column} IS NOT NULL
           AND 1 - ({column} <=> %(v)s::vector({dim})) > %(threshold)s
         ORDER BY {column} <=> %(v)s::vector({dim})
         LIMIT %(limit)s
    """
    with get_pool().connection() as conn:
        return conn.execute(sql, {"v": to_pgvector(vector), "threshold": threshold,
                                  "limit": limit}).fetchall()


def cache_get(model: str, query_hash: str) -> list[float] | None:
    """Ambil embedding dari cache sekaligus catat pemakaian (hits, last_used_at)."""
    with get_pool().connection() as conn:
        row = conn.execute(
            "UPDATE query_embedding_cache SET hits = hits + 1, last_used_at = now() "
            "WHERE model = %s AND query_hash = %s RETURNING embedding::text AS v",
            (model, query_hash)).fetchone()
    return json.loads(row["v"]) if row else None


def cache_put(model: str, query_hash: str, vector: list[float], ttl_days: int) -> None:
    with get_pool().connection() as conn:
        conn.execute(
            "INSERT INTO query_embedding_cache (model, query_hash, embedding) "
            "VALUES (%s, %s, %s::vector) ON CONFLICT DO NOTHING",
            (model, query_hash, to_pgvector(vector)))
        # Pembersihan murah & sesekali: buang entri yang lama tak dipakai.
        if random.random() < 0.01:
            conn.execute("DELETE FROM query_embedding_cache "
                         "WHERE last_used_at < now() - make_interval(days => %s)", (ttl_days,))


def apply_schema(schema_file: Path = SCHEMA_FILE) -> None:
    """Jalankan db/schema.sql (idempotent) — dipakai script seed & tambah KB."""
    with get_pool().connection() as conn:
        conn.execute(schema_file.read_text(encoding="utf-8"))
