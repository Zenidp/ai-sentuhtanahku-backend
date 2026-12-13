"""Konfigurasi dari environment variable — satu-satunya tempat membaca os.getenv.

Saat jalan di Docker, env datang dari docker-compose. Saat jalan langsung
(`uvicorn main:app`), file `apps/api/.env` dimuat otomatis tanpa menimpa env
yang sudah ada.
"""

import os
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Loader .env minimal (KEY=VALUE) — tanpa dependensi python-dotenv."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


_load_dotenv(API_DIR / ".env")


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _collect_gemini_keys() -> list[str]:
    """GEMINI_API_KEYS="k1,k2,k3" dan/atau GEMINI_API_KEY, GEMINI_API_KEY_2.._5.

    Urutan dipertahankan, duplikat dibuang.
    """
    raw = _env("GEMINI_API_KEYS").split(",")
    for name in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3",
                 "GEMINI_API_KEY_4", "GEMINI_API_KEY_5"):
        raw.append(_env(name))
    return list(dict.fromkeys(k.strip() for k in raw if k.strip()))


# --- Database (Postgres + pgvector) ---
# Lokal/Docker: postgresql://senta:***@db:5432/senta_kb
# Supabase    : connection string dari Project Settings → Database
DATABASE_URL = _env("DATABASE_URL")

# --- Keamanan ---
# Kalau diisi, /api/chat dan /test-provider/* wajib header `X-API-Key`.
# Kosong = terbuka (hanya untuk development lokal).
SENTA_API_KEY = _env("SENTA_API_KEY")

# --- Embedding (ADR-0005) ---
# Gemini = satu-satunya embedding acuan. Cadangan bge-m3 (Cloudflare) hanya dipakai bila
# diset "bge" — untuk darurat saat Gemini mati lama (lalu `make seed` + `make restart`).
EMBEDDING_FALLBACK = _env("EMBEDDING_FALLBACK", "none").lower()
if EMBEDDING_FALLBACK not in ("none", "bge"):
    raise ValueError("EMBEDDING_FALLBACK harus 'none' atau 'bge'")
# Cache embedding pertanyaan di Postgres (hemat kuota Gemini & tetap jalan untuk
# pertanyaan yang pernah ditanyakan walau Gemini sedang down).
EMBEDDING_CACHE = _env("EMBEDDING_CACHE", "true").lower() not in ("0", "false", "no")
EMBEDDING_CACHE_TTL_DAYS = int(_env("EMBEDDING_CACHE_TTL_DAYS", "90"))

# --- RAG ---
RAG_MATCH_THRESHOLD = float(_env("RAG_MATCH_THRESHOLD", "0.5"))
RAG_MATCH_COUNT = int(_env("RAG_MATCH_COUNT", "3"))
RAG_HISTORY_TURNS = int(_env("RAG_HISTORY_TURNS", "4"))

# --- LLM fallback chain ---
LLM_CHAIN_FILE = Path(_env("LLM_CHAIN_FILE") or API_DIR / "config" / "llm_chain.toml")
# Batas total waktu mencoba seluruh chain. Web (Next.js) memutus di 60 detik,
# jadi API harus menyerah lebih dulu dan membalas error yang jelas.
LLM_TOTAL_TIMEOUT = float(_env("LLM_TOTAL_TIMEOUT", "45"))
# Jatah per model. Model sehat menjawab 2–15 dtk (uji 1 Des 2026); di atas 20 dtk hampir
# pasti sedang kewalahan — lebih baik pindah ke model berikutnya.
LLM_CALL_TIMEOUT = float(_env("LLM_CALL_TIMEOUT", "20"))
LLM_MAX_TOKENS = int(_env("LLM_MAX_TOKENS", "2048"))

# --- Kunci provider AI ---
GEMINI_API_KEYS = _collect_gemini_keys()
GROQ_API_KEY = _env("GROQ_API_KEY")
CEREBRAS_API_KEY = _env("CEREBRAS_API_KEY")
MISTRAL_API_KEY = _env("MISTRAL_API_KEY")
SAMBANOVA_API_KEY = _env("SAMBANOVA_API_KEY")
NVIDIA_NIM_API_KEY = _env("NVIDIA_NIM_API_KEY")
OPENROUTER_API_KEY = _env("OPENROUTER_API_KEY")
SCALEWAY_API_KEY = _env("SCALEWAY_API_KEY")
CLOUDFLARE_ACCOUNT_ID = _env("CLOUDFLARE_ACCOUNT_ID")
CLOUDFLARE_API_TOKEN = _env("CLOUDFLARE_API_TOKEN")
OVH_AI_ENDPOINTS_ACCESS_TOKEN = _env("OVH_AI_ENDPOINTS_ACCESS_TOKEN")  # opsional
ZAI_API_KEY = _env("ZAI_API_KEY")
LLM7_API_KEY = _env("LLM7_API_KEY")

PUBLIC_SITE_URL = _env("PUBLIC_SITE_URL", "https://ai-sentuhtanahku-ui.vercel.app")
