"""Embedding teks — tanpa model di server, semuanya lewat API (ADR-0001, ADR-0005).

- **Gemini `gemini-embedding-001` (768 dim) = satu-satunya acuan.** Semua kalibrasi,
  evaluasi, dan desain isi KB mengacu ke model ini. Fallback lintas beberapa API key
  (sebaiknya dari project Google yang berbeda).
- **Cache** (tabel `query_embedding_cache`): pertanyaan yang sama (setelah dinormalisasi)
  tidak memanggil Gemini lagi — hemat kuota dan tetap jalan saat Gemini down.
- **bge-m3 via Cloudflare (1024 dim) = cadangan darurat, default MATI**
  (`EMBEDDING_FALLBACK=none`). Vektor beda model tidak bisa dibandingkan, jadi bge-m3
  memakai kolom sendiri (`embedding_bge`). `embed_query` mengembalikan nama kolom pasangannya.
"""

import hashlib
import logging
import re

import requests
from google import genai
from google.genai import types

from app import config, db
from app.redact import redact

log = logging.getLogger(__name__)

GEMINI_MODEL = "gemini-embedding-001"
GEMINI_DIM = 768
BGE_MODEL = "@cf/baai/bge-m3"
BGE_DIM = 1024


class EmbeddingError(Exception):
    pass


# ---------------------------------------------------------------------------
# Gemini (acuan)
# ---------------------------------------------------------------------------

def embed_gemini(text: str) -> list[float]:
    if not config.GEMINI_API_KEYS:
        raise EmbeddingError("GEMINI_API_KEYS belum diset.")
    errors = []
    for idx, key in enumerate(config.GEMINI_API_KEYS, start=1):
        try:
            client = genai.Client(api_key=key, http_options=types.HttpOptions(
                api_version="v1beta", timeout=15_000,
                retry_options=types.HttpRetryOptions(attempts=2)))
            resp = client.models.embed_content(
                model=GEMINI_MODEL,
                contents=text,
                config=types.EmbedContentConfig(output_dimensionality=GEMINI_DIM),
            )
            return list(resp.embeddings[0].values)
        except Exception as e:  # noqa: BLE001 — coba key berikutnya
            log.warning("[embed] Gemini key #%d gagal: %s", idx, redact(e))
            errors.append(f"key#{idx}: {redact(e)}")
    raise EmbeddingError("Semua GEMINI key gagal: " + " | ".join(errors))


# ---------------------------------------------------------------------------
# Cache embedding pertanyaan
# ---------------------------------------------------------------------------

_SPACES = re.compile(r"\s+")
_EDGE_PUNCT = re.compile(r"^[\s\W_]+|[\s\W_]+$")


def normalize_query(text: str) -> str:
    """'  Apa syarat BALIK nama?? ' → 'apa syarat balik nama'."""
    return _EDGE_PUNCT.sub("", _SPACES.sub(" ", text.lower())).strip()


def query_hash(text: str) -> str:
    return hashlib.sha256(normalize_query(text).encode("utf-8")).hexdigest()


def _cache_get(text: str) -> list[float] | None:
    if not config.EMBEDDING_CACHE:
        return None
    try:
        return db.cache_get(GEMINI_MODEL, query_hash(text))
    except Exception as e:  # noqa: BLE001 — cache tidak boleh menjatuhkan chat
        log.warning("[embed-cache] gagal baca: %s", redact(e))
        return None


def _cache_put(text: str, vector: list[float]) -> None:
    if not config.EMBEDDING_CACHE:
        return
    try:
        db.cache_put(GEMINI_MODEL, query_hash(text), vector, config.EMBEDDING_CACHE_TTL_DAYS)
    except Exception as e:  # noqa: BLE001
        log.warning("[embed-cache] gagal simpan: %s", redact(e))


# ---------------------------------------------------------------------------
# bge-m3 (cadangan darurat, opsional)
# ---------------------------------------------------------------------------

def bge_available() -> bool:
    """Kredensial Cloudflare ada (belum tentu cadangan diaktifkan)."""
    return bool(config.CLOUDFLARE_ACCOUNT_ID and config.CLOUDFLARE_API_TOKEN)


def bge_enabled() -> bool:
    """Cadangan bge-m3 aktif: EMBEDDING_FALLBACK=bge DAN kredensial Cloudflare ada."""
    return config.EMBEDDING_FALLBACK == "bge" and bge_available()


def embed_bge(texts: list[str]) -> list[list[float]]:
    """bge-m3 lewat Cloudflare Workers AI. Menerima banyak teks sekaligus."""
    if not bge_available():
        raise EmbeddingError("CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN belum diset.")
    url = (f"https://api.cloudflare.com/client/v4/accounts/"
           f"{config.CLOUDFLARE_ACCOUNT_ID}/ai/run/{BGE_MODEL}")
    resp = requests.post(
        url,
        headers={"Authorization": f"Bearer {config.CLOUDFLARE_API_TOKEN}"},
        json={"text": texts},
        timeout=30,
    )
    resp.raise_for_status()
    result = resp.json().get("result") or {}
    data = result.get("data")
    if not data or len(data[0]) != BGE_DIM:
        raise EmbeddingError(f"Format respons bge-m3 tidak dikenal: {str(result)[:200]}")
    return data


# ---------------------------------------------------------------------------
# Titik masuk untuk chat
# ---------------------------------------------------------------------------

def embed_query(text: str) -> tuple[list[float], str]:
    """Embed pertanyaan user. Return (vektor, nama_kolom_di_tabel_KB).

    Urutan: cache → Gemini → (bila EMBEDDING_FALLBACK=bge) bge-m3.
    """
    cached = _cache_get(text)
    if cached is not None:
        return cached, "embedding"
    try:
        vector = embed_gemini(text)
    except EmbeddingError as gemini_err:
        if not bge_enabled():
            raise
        log.warning("[embed] Gemini gagal, pakai cadangan bge-m3: %s", gemini_err)
        try:
            return embed_bge([text])[0], "embedding_bge"
        except Exception as e:
            raise EmbeddingError(f"Gemini & bge-m3 gagal. Gemini: {gemini_err} | "
                                 f"bge-m3: {redact(e)}") from e
    _cache_put(text, vector)
    return vector, "embedding"
