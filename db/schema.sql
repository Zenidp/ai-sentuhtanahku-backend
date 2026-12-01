-- Skema knowledge base Senta (Postgres + pgvector).
--
-- Idempotent: aman dijalankan berulang, termasuk pada database Supabase lama
-- (kolom baru ditambahkan lewat ADD COLUMN IF NOT EXISTS).
-- Dijalankan otomatis oleh container Postgres saat volume pertama kali dibuat,
-- dan oleh scripts/seed_kb.py sebelum mengisi data.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS bpn_knowledge_base (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    content          text  NOT NULL,                -- isi yang dibaca LLM; baris pertama = judul
    content_to_embed text  NOT NULL,                -- teks yang di-embed (ditulis seperti pertanyaan user)
    metadata         jsonb NOT NULL DEFAULT '{}'::jsonb,
    embedding        vector(768)                    -- Gemini gemini-embedding-001 (utama)
);

-- Kolom tambahan (Des 2026). Ditulis terpisah agar juga berlaku untuk tabel lama.
ALTER TABLE bpn_knowledge_base
    ADD COLUMN IF NOT EXISTS embedding_bge vector(1024),  -- bge-m3 via Cloudflare (cadangan bila Gemini gagal)
    ADD COLUMN IF NOT EXISTS created_at timestamptz NOT NULL DEFAULT now(),
    ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();

-- Cache embedding pertanyaan user (ADR-0005). Kunci = model + hash pertanyaan yang sudah
-- dinormalisasi. Teks pertanyaan TIDAK disimpan (bisa memuat data pribadi warga) — hanya
-- hash SHA-256-nya. Ganti model embedding → kunci berbeda → cache lama otomatis tak terpakai.
CREATE TABLE IF NOT EXISTS query_embedding_cache (
    model        text        NOT NULL,
    query_hash   text        NOT NULL,
    embedding    vector(768) NOT NULL,
    hits         integer     NOT NULL DEFAULT 0,
    created_at   timestamptz NOT NULL DEFAULT now(),
    last_used_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (model, query_hash)
);
CREATE INDEX IF NOT EXISTS query_embedding_cache_last_used_idx
    ON query_embedding_cache (last_used_at);

-- Fungsi kompatibilitas dengan RPC Supabase lama (`/rest/v1/rpc/match_bpn_knowledge`).
-- Backend baru tidak memakainya (query langsung di app/db.py), tapi tetap
-- disediakan supaya alat/skrip lama yang memanggil RPC ini tidak patah.
CREATE OR REPLACE FUNCTION match_bpn_knowledge(
    query_embedding vector(768),
    match_threshold float,
    match_count int
)
RETURNS TABLE (id uuid, content text, metadata jsonb, similarity float)
LANGUAGE sql STABLE
AS $$
    SELECT kb.id, kb.content, kb.metadata,
           1 - (kb.embedding <=> query_embedding) AS similarity
      FROM bpn_knowledge_base kb
     WHERE kb.embedding IS NOT NULL
       AND 1 - (kb.embedding <=> query_embedding) > match_threshold
     ORDER BY kb.embedding <=> query_embedding
     LIMIT match_count;
$$;
