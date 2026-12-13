"""Pemanggil LLM + fallback chain.

- Daftar & urutan model ada di `config/llm_chain.toml` (bukan di kode), jadi
  mengganti/menambah model gratis cukup edit file itu lalu restart container.
- Semua provider kecuali Gemini memakai format OpenAI-compatible (termasuk Cloudflare
  lewat /ai/v1/chat/completions), jadi cukup satu fungsi `_openai_compatible`.
- Circuit breaker: model yang baru saja gagal "diistirahatkan" sementara
  (lama istirahat tergantung jenis error) supaya request berikutnya tidak
  membuang waktu menunggu model yang jelas sedang mati.
- Batas waktu total (LLM_TOTAL_TIMEOUT) supaya API menyerah sebelum web
  memutus koneksi.
"""

import logging
import time
import tomllib
from collections.abc import Callable
from dataclasses import dataclass

import requests
from google import genai
from google.genai import types

from app import config
from app.redact import redact

log = logging.getLogger(__name__)


class LLMError(Exception):
    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code  # status HTTP terakhir (dibaca circuit breaker)


# ---------------------------------------------------------------------------
# Provider
# ---------------------------------------------------------------------------

def _openai_compatible(url: str, key: str, extra_headers: dict | None = None):
    # key kosong = provider anonim (mis. OVHcloud tanpa token) → tanpa header Authorization.
    auth = {"Authorization": f"Bearer {key}"} if key else {}

    def call(prompt: str, model: str, timeout: float) -> str:
        resp = requests.post(
            url,
            headers={**auth, "Content-Type": "application/json", **(extra_headers or {})},
            json={"model": model, "messages": [{"role": "user", "content": prompt}],
                  "max_tokens": config.LLM_MAX_TOKENS},
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError(f"Format respons tidak dikenal: {str(data)[:200]}") from e
        if not content or not content.strip():
            raise LLMError("Respons kosong.")
        return content
    return call


GEMINI_MIN_TIMEOUT_MS = 10_500


def _gemini(prompt: str, model: str, timeout: float) -> str:
    # `timeout` adalah jatah TOTAL untuk model ini — dibagi lintas key, bukan per key,
    # supaya beberapa key yang sama-sama menggantung tidak menghabiskan waktu seluruh chain.
    deadline = time.monotonic() + timeout
    errors = []
    last_code: int | None = None
    for idx, key in enumerate(config.GEMINI_API_KEYS, start=1):
        remaining = deadline - time.monotonic()
        if idx > 1 and remaining < 2:
            errors.append(f"key#{idx}: jatah waktu habis")
            break
        try:
            # v1beta: alias seperti `gemini-flash-lite-latest` hanya ada di v1beta
            # (SDK google-genai versi baru default ke v1 → 404).
            # attempts=1: matikan retry internal SDK — fallback chain sudah jadi retry-nya.
            # Timeout min. 10 dtk: API Gemini menolak deadline < 10 dtk dengan 400
            # ("Minimum allowed deadline is 10s") — model sehat jadi ikut gagal.
            client = genai.Client(api_key=key, http_options=types.HttpOptions(
                api_version="v1beta", timeout=max(int(remaining * 1000), GEMINI_MIN_TIMEOUT_MS),
                retry_options=types.HttpRetryOptions(attempts=1)))
            text = client.models.generate_content(model=model, contents=prompt).text
            if text and text.strip():
                return text
            errors.append(f"key#{idx}: respons kosong")
        except Exception as e:  # noqa: BLE001 — coba key berikutnya
            last_code = _status_code(e) or last_code
            errors.append(f"key#{idx}: {redact(e)}")
    raise LLMError("Semua GEMINI key gagal: " + " | ".join(errors), code=last_code)


@dataclass(frozen=True)
class Provider:
    call: Callable[[str, str, float], str]
    has_key: Callable[[], bool]


def _build_providers() -> dict[str, Provider]:
    c = config
    return {
        "openrouter": Provider(
            _openai_compatible("https://openrouter.ai/api/v1/chat/completions",
                               c.OPENROUTER_API_KEY,
                               {"HTTP-Referer": c.PUBLIC_SITE_URL, "X-Title": "Sentuh Tanahku AI"}),
            lambda: bool(c.OPENROUTER_API_KEY)),
        "groq": Provider(
            _openai_compatible("https://api.groq.com/openai/v1/chat/completions", c.GROQ_API_KEY),
            lambda: bool(c.GROQ_API_KEY)),
        "cerebras": Provider(
            _openai_compatible("https://api.cerebras.ai/v1/chat/completions", c.CEREBRAS_API_KEY),
            lambda: bool(c.CEREBRAS_API_KEY)),
        "sambanova": Provider(
            _openai_compatible("https://api.sambanova.ai/v1/chat/completions", c.SAMBANOVA_API_KEY),
            lambda: bool(c.SAMBANOVA_API_KEY)),
        "mistral": Provider(
            _openai_compatible("https://api.mistral.ai/v1/chat/completions", c.MISTRAL_API_KEY),
            lambda: bool(c.MISTRAL_API_KEY)),
        "nvidia": Provider(
            _openai_compatible("https://integrate.api.nvidia.com/v1/chat/completions",
                               c.NVIDIA_NIM_API_KEY),
            lambda: bool(c.NVIDIA_NIM_API_KEY)),
        "scaleway": Provider(
            _openai_compatible("https://api.scaleway.ai/v1/chat/completions", c.SCALEWAY_API_KEY),
            lambda: bool(c.SCALEWAY_API_KEY)),
        # Endpoint OpenAI-compatible Workers AI: satu format untuk semua model Cloudflare
        # (termasuk gpt-oss yang formatnya beda di /ai/run). Diuji 1 Des 2026.
        "cloudflare": Provider(
            _openai_compatible(f"https://api.cloudflare.com/client/v4/accounts/"
                               f"{c.CLOUDFLARE_ACCOUNT_ID}/ai/v1/chat/completions",
                               c.CLOUDFLARE_API_TOKEN),
            lambda: bool(c.CLOUDFLARE_ACCOUNT_ID and c.CLOUDFLARE_API_TOKEN)),
        # OVHcloud AI Endpoints: boleh TANPA token (anonim, ±2 req/menit per IP).
        # Token opsional menaikkan batas. Diuji 13 Des 2026.
        "ovhcloud": Provider(
            _openai_compatible("https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions",
                               c.OVH_AI_ENDPOINTS_ACCESS_TOKEN),
            lambda: True),
        # Z.ai (pembuat GLM): GLM-*-Flash gratis, perlu key.
        "zai": Provider(
            _openai_compatible("https://api.z.ai/api/paas/v4/chat/completions", c.ZAI_API_KEY),
            lambda: bool(c.ZAI_API_KEY)),
        # LLM7.io: agregator pihak ketiga — hanya model terbuka, di ekor chain.
        "llm7": Provider(
            _openai_compatible("https://api.llm7.io/v1/chat/completions", c.LLM7_API_KEY),
            lambda: bool(c.LLM7_API_KEY)),
        "gemini": Provider(_gemini, lambda: bool(c.GEMINI_API_KEYS)),
    }


PROVIDERS = _build_providers()


# ---------------------------------------------------------------------------
# Chain
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ChainEntry:
    provider: str
    model: str
    note: str = ""


def load_chain(path=None) -> list[ChainEntry]:
    path = path or config.LLM_CHAIN_FILE
    with open(path, "rb") as f:
        data = tomllib.load(f)
    chain = []
    for item in data.get("model", []):
        if not item.get("enabled", True):
            continue
        if item["provider"] not in PROVIDERS:
            raise ValueError(f"Provider tidak dikenal di {path}: {item['provider']}")
        chain.append(ChainEntry(item["provider"], item["model"], item.get("note", "")))
    if not chain:
        raise ValueError(f"Tidak ada model aktif di {path}")
    return chain


CHAIN = load_chain()

# ---------------------------------------------------------------------------
# Circuit breaker
# ---------------------------------------------------------------------------

_cooldown_until: dict[tuple[str, str], float] = {}
_fail_count: dict[tuple[str, str], int] = {}
_last_error: dict[tuple[str, str], str] = {}


def _status_code(exc: Exception) -> int | None:
    resp = getattr(exc, "response", None)
    code = getattr(resp, "status_code", None) or getattr(exc, "code", None)
    return code if isinstance(code, int) else None


def _cooldown_seconds(exc: Exception, failures: int) -> float:
    """Lama istirahat. Gagal berturut-turut → istirahat makin lama (backoff eksponensial),
    supaya model yang sedang kewalahan berjam-jam (mis. Gemini 503 "high demand") tidak
    terus menyedot waktu tiap pertanyaan."""
    code = _status_code(exc)
    if code in (401, 402, 403, 404, 410):
        return 30 * 60                                   # key/model mati/berbayar
    if code == 429:
        return min(60 * 2 ** (failures - 1), 15 * 60)    # rate limit: 1, 2, 4 … maks 15 mnt
    return min(30 * 2 ** (failures - 1), 10 * 60)        # 5xx/timeout: 30 dtk … maks 10 mnt


def _mark_failed(entry: ChainEntry, exc: Exception) -> None:
    key = (entry.provider, entry.model)
    _fail_count[key] = _fail_count.get(key, 0) + 1
    _cooldown_until[key] = time.monotonic() + _cooldown_seconds(exc, _fail_count[key])
    _last_error[key] = redact(exc)[:300]


def _mark_ok(entry: ChainEntry) -> None:
    key = (entry.provider, entry.model)
    _cooldown_until.pop(key, None)
    _fail_count.pop(key, None)


def chain_status() -> list[dict]:
    now = time.monotonic()
    out = []
    for e in CHAIN:
        key = (e.provider, e.model)
        rest = max(0.0, _cooldown_until.get(key, 0) - now)
        out.append({
            "provider": e.provider, "model": e.model, "note": e.note,
            "has_key": PROVIDERS[e.provider].has_key(),
            "cooldown_seconds": round(rest), "consecutive_failures": _fail_count.get(key, 0),
            "last_error": _last_error.get(key),
        })
    return out


# ---------------------------------------------------------------------------
# API publik modul
# ---------------------------------------------------------------------------

def call_model(provider: str, model: str, prompt: str,
               timeout: float | None = None) -> str:
    """Panggil satu model langsung (tanpa chain) — untuk endpoint test."""
    if provider not in PROVIDERS:
        raise LLMError(f"Provider tidak dikenal: {provider}")
    p = PROVIDERS[provider]
    if not p.has_key():
        raise LLMError(f"API key untuk '{provider}' belum diset.")
    return p.call(prompt, model, timeout or config.LLM_CALL_TIMEOUT)


def _attempt(entry: ChainEntry, prompt: str, deadline: float,
             errors: list[str]) -> tuple[str, str, str] | None:
    remaining = deadline - time.monotonic()
    # < 6 dtk: tidak dicoba lagi (Gemini butuh min. 10 dtk; total tetap di bawah 55 dtk web).
    if remaining < 6:
        return None
    # Maks separuh sisa waktu (min. 10 dtk) → satu model yang menggantung tidak bisa
    # menghabiskan seluruh jatah; model berikutnya selalu masih kebagian giliran.
    budget = min(config.LLM_CALL_TIMEOUT, max(remaining / 2, 10.0), remaining)
    try:
        answer = PROVIDERS[entry.provider].call(prompt, entry.model, budget)
    except Exception as e:  # noqa: BLE001 — lanjut ke model berikutnya
        log.warning("[fallback] %s/%s gagal: %s", entry.provider, entry.model, redact(e))
        errors.append(f"{entry.provider}/{entry.model}: {redact(e)[:150]}")
        _mark_failed(entry, e)
        return None
    _mark_ok(entry)
    return answer, entry.provider, entry.model


def generate(prompt: str) -> tuple[str, str, str]:
    """Coba model di CHAIN berurutan. Return (jawaban, provider, model)."""
    deadline = time.monotonic() + config.LLM_TOTAL_TIMEOUT
    errors: list[str] = []
    resting: list[ChainEntry] = []
    for entry in CHAIN:
        if not PROVIDERS[entry.provider].has_key():
            continue
        if _cooldown_until.get((entry.provider, entry.model), 0) > time.monotonic():
            resting.append(entry)
            continue
        if result := _attempt(entry, prompt, deadline, errors):
            return result
    # Semua model "sehat" gagal → beri kesempatan kedua untuk yang sedang istirahat,
    # daripada langsung menyerah ke user.
    for entry in resting:
        if result := _attempt(entry, prompt, deadline, errors):
            return result
    if time.monotonic() >= deadline - 3:
        errors.append("batas waktu total habis")
    raise LLMError("Semua LLM gagal. " + " | ".join(errors))
