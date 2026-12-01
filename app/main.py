"""Aplikasi FastAPI Senta.

Alur /api/chat:
  1. embedding pertanyaan (Gemini, cadangan bge-m3)   → app/embedding.py
  2. cari 3 dokumen KB termirip di Postgres/pgvector   → app/db.py
  3. susun prompt (persona + riwayat + dokumen)        → app/prompt.py
  4. fallback chain LLM gratis                         → app/llm.py
"""

import hmac
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app import config, db, embedding, llm, prompt
from app.redact import redact

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("senta")

TEST_PROMPT = "Jawab singkat: apa itu hak tanggungan?"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not config.SENTA_API_KEY:
        log.warning("SENTA_API_KEY kosong — /api/chat & /test-provider TERBUKA untuk publik. "
                    "Hanya boleh untuk development lokal.")
    log.info("LLM chain aktif: %d model dari %s", len(llm.CHAIN), config.LLM_CHAIN_FILE.name)
    yield
    db.close_pool()


app = FastAPI(title="API AI Sentuh Tanahku (Senta)", lifespan=lifespan)


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Wajibkan header X-API-Key bila SENTA_API_KEY diset."""
    if not config.SENTA_API_KEY:
        return
    if not x_api_key or not hmac.compare_digest(x_api_key, config.SENTA_API_KEY):
        raise HTTPException(status_code=401, detail="API key tidak valid.")


class ChatRequest(BaseModel):
    pesan: str = Field(min_length=1, max_length=4000)
    session_id: str = "default"
    riwayat: list[dict[str, str]] = []


# --- Health ---------------------------------------------------------------

@app.get("/")
def read_root():
    return {"status": "Sistem RAG Sentuh Tanahku (Genius + Memory Mode) Aktif!"}


@app.get("/health")
def health():
    """Liveness murni — tidak menyentuh DB maupun LLM (dipakai Docker healthcheck)."""
    return {"status": "ok"}


@app.get("/health/db")
def health_db():
    """Query murah ke database, untuk cron/uptime monitor. Tidak memanggil LLM/embedding."""
    try:
        return {"status": "ok", "db": "reachable", "rows_seen": db.ping()}
    except Exception as e:
        log.error("[health_db] %s", redact(e))
        raise HTTPException(status_code=503, detail="Database tidak dapat dijangkau.") from e


# --- Chat -----------------------------------------------------------------

@app.post("/api/chat", dependencies=[Depends(require_api_key)])
def chat_endpoint(request: ChatRequest):
    try:
        vector, column = embedding.embed_query(request.pesan)
        documents = db.search(vector, column=column)
        konteks, sumber = prompt.build_context(documents)
        teks_prompt = prompt.build_prompt(request.pesan, konteks,
                                          prompt.build_history(request.riwayat))
        jawaban, provider, model = llm.generate(teks_prompt)
    except Exception as e:
        # Detail lengkap HANYA di log server — jangan dikirim ke client.
        log.error("[chat] %s", redact(e))
        raise HTTPException(status_code=502,
                            detail="Layanan AI sedang bermasalah. Coba lagi beberapa saat lagi.") from e

    log.info("[chat] dijawab %s/%s, %d dokumen (%s)", provider, model, len(documents), column)
    return {
        "status": "success",
        "provider": provider,
        "model_used": model,
        "jawaban": jawaban,
        "sumber": sumber,
    }


# --- Operasional (wajib API key) -----------------------------------------

@app.get("/llm/status", dependencies=[Depends(require_api_key)])
def llm_status():
    """Daftar model aktif + status circuit breaker (berapa lama sedang diistirahatkan)."""
    return {"chain_file": config.LLM_CHAIN_FILE.name, "models": llm.chain_status()}


@app.get("/test-provider/{provider}/{model:path}", dependencies=[Depends(require_api_key)])
def test_provider_model(provider: str, model: str):
    """Uji satu model spesifik, mis. /test-provider/groq/openai/gpt-oss-120b"""
    try:
        jawaban = llm.call_model(provider, model, TEST_PROMPT)
    except Exception as e:
        raise HTTPException(status_code=500, detail={"message": f"{provider}/{model} gagal.",
                                                     "error": redact(e)}) from e
    return {"status": "success", "provider": provider, "model": model, "jawaban": jawaban}


@app.get("/test-provider/{provider}", dependencies=[Depends(require_api_key)])
def test_provider(provider: str):
    """Uji model-model sebuah provider sesuai urutan chain; berhenti di yang pertama berhasil."""
    models = [e.model for e in llm.CHAIN if e.provider == provider]
    if not models:
        available = sorted({e.provider for e in llm.CHAIN})
        raise HTTPException(status_code=400,
                            detail=f"Provider tidak ada di chain aktif. Pilihan: {available}")
    errors = []
    for model in models:
        try:
            jawaban = llm.call_model(provider, model, TEST_PROMPT)
            return {"status": "success", "provider": provider, "model": model, "jawaban": jawaban}
        except Exception as e:  # noqa: BLE001
            errors.append(f"{model}: {redact(e)}")
    raise HTTPException(status_code=500, detail={"message": f"Semua model '{provider}' gagal.",
                                                 "errors": errors})
