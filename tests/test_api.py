"""Test unit API — tanpa jaringan & tanpa database (semua dependensi luar di-mock).

Jalankan: cd apps/api && pip install -r requirements-dev.txt && pytest
"""

import pytest
from fastapi.testclient import TestClient

from app import config, db, embedding, llm
from app.main import app
from app.redact import redact

DOC = {"id": "x", "content": "BALIK NAMA\n\nIsi...", "content_to_embed": "q",
       "metadata": {"kategori_layanan": "Peralihan Hak", "referensi_hukum": "PP 24/1997"},
       "similarity": 0.9}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(embedding, "embed_query", lambda text: ([0.0] * 768, "embedding"))
    monkeypatch.setattr(db, "search", lambda vector, column="embedding": [DOC])
    monkeypatch.setattr(llm, "generate", lambda prompt: ("Jawaban Senta", "groq", "m"))
    return TestClient(app)


def test_health_tanpa_db(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_chat_sukses_dan_sumber(client, monkeypatch):
    monkeypatch.setattr(config, "SENTA_API_KEY", "")
    r = client.post("/api/chat", json={"pesan": "syarat balik nama?", "riwayat": []})
    assert r.status_code == 200
    body = r.json()
    assert body["jawaban"] == "Jawaban Senta"
    assert body["sumber"] == ["Peralihan Hak (PP 24/1997)"]


def test_chat_wajib_api_key_bila_diset(client, monkeypatch):
    monkeypatch.setattr(config, "SENTA_API_KEY", "rahasia")
    assert client.post("/api/chat", json={"pesan": "a"}).status_code == 401
    assert client.post("/api/chat", json={"pesan": "a"},
                       headers={"X-API-Key": "salah"}).status_code == 401
    assert client.post("/api/chat", json={"pesan": "a"},
                       headers={"X-API-Key": "rahasia"}).status_code == 200
    assert client.get("/test-provider/groq").status_code == 401
    assert client.get("/llm/status").status_code == 401


def test_chat_error_tidak_bocorkan_detail(client, monkeypatch):
    monkeypatch.setattr(config, "SENTA_API_KEY", "")

    def boom(prompt):
        raise llm.LLMError("key AIzaSyRAHASIA1234567890 gagal")
    monkeypatch.setattr(llm, "generate", boom)
    r = client.post("/api/chat", json={"pesan": "a"})
    assert r.status_code == 502
    assert "AIza" not in r.text


def test_riwayat_tanpa_role_tidak_error(client, monkeypatch):
    monkeypatch.setattr(config, "SENTA_API_KEY", "")
    r = client.post("/api/chat", json={"pesan": "a", "riwayat": [{"content": "halo"}]})
    assert r.status_code == 200


def test_chain_file_valid():
    chain = llm.load_chain()
    assert chain, "chain kosong"
    assert all(e.provider in llm.PROVIDERS for e in chain)


def test_fallback_lanjut_ke_model_berikutnya(monkeypatch):
    calls = []

    def gagal(prompt, model, timeout):
        calls.append(model)
        raise llm.LLMError("mati")

    def ok(prompt, model, timeout):
        calls.append(model)
        return "jawab"

    monkeypatch.setattr(llm, "CHAIN", [llm.ChainEntry("p1", "a"), llm.ChainEntry("p2", "b")])
    monkeypatch.setattr(llm, "PROVIDERS", {"p1": llm.Provider(gagal, lambda: True),
                                           "p2": llm.Provider(ok, lambda: True)})
    monkeypatch.setattr(llm, "_cooldown_until", {})
    assert llm.generate("x") == ("jawab", "p2", "b")
    # Model yang gagal diistirahatkan → request berikutnya langsung ke model kedua
    assert llm.generate("x") == ("jawab", "p2", "b")
    assert calls == ["a", "b", "b"]


def test_normalisasi_pertanyaan_untuk_cache():
    assert embedding.normalize_query("  Apa syarat BALIK   nama?? ") == "apa syarat balik nama"
    assert embedding.query_hash("Sertifikat hilang!") == embedding.query_hash("sertifikat hilang")
    assert embedding.query_hash("sertifikat hilang") != embedding.query_hash("sertifikat rusak")


def test_cache_hit_tidak_panggil_gemini(monkeypatch):
    monkeypatch.setattr(embedding.config, "EMBEDDING_CACHE", True)
    monkeypatch.setattr(embedding.db, "cache_get", lambda model, h: [0.5] * 768)

    def gemini_dilarang(text):
        raise AssertionError("Gemini tidak boleh dipanggil saat cache hit")
    monkeypatch.setattr(embedding, "embed_gemini", gemini_dilarang)
    assert embedding.embed_query("syarat balik nama") == ([0.5] * 768, "embedding")


def test_cache_miss_simpan_hasil_gemini(monkeypatch):
    disimpan = []
    monkeypatch.setattr(embedding.config, "EMBEDDING_CACHE", True)
    monkeypatch.setattr(embedding.db, "cache_get", lambda model, h: None)
    monkeypatch.setattr(embedding.db, "cache_put", lambda model, h, v, ttl: disimpan.append(h))
    monkeypatch.setattr(embedding, "embed_gemini", lambda text: [0.1] * 768)
    assert embedding.embed_query("syarat roya")[1] == "embedding"
    assert disimpan == [embedding.query_hash("syarat roya")]


def test_cache_error_tidak_jatuhkan_chat(monkeypatch):
    monkeypatch.setattr(embedding.config, "EMBEDDING_CACHE", True)

    def db_mati(*a):
        raise RuntimeError("db down")
    monkeypatch.setattr(embedding.db, "cache_get", db_mati)
    monkeypatch.setattr(embedding.db, "cache_put", db_mati)
    monkeypatch.setattr(embedding, "embed_gemini", lambda text: [0.1] * 768)
    assert embedding.embed_query("x")[1] == "embedding"


def test_bge_default_mati(monkeypatch):
    """EMBEDDING_FALLBACK=none (default): Gemini gagal → error, bge-m3 TIDAK dipakai."""
    monkeypatch.setattr(embedding.config, "EMBEDDING_CACHE", False)
    monkeypatch.setattr(embedding.config, "EMBEDDING_FALLBACK", "none")
    monkeypatch.setattr(embedding.config, "CLOUDFLARE_ACCOUNT_ID", "acc")
    monkeypatch.setattr(embedding.config, "CLOUDFLARE_API_TOKEN", "tok")

    def gagal(text):
        raise embedding.EmbeddingError("gemini mati")

    def bge_dilarang(texts):
        raise AssertionError("bge-m3 tidak boleh dipanggil saat EMBEDDING_FALLBACK=none")
    monkeypatch.setattr(embedding, "embed_gemini", gagal)
    monkeypatch.setattr(embedding, "embed_bge", bge_dilarang)
    with pytest.raises(embedding.EmbeddingError):
        embedding.embed_query("x")
    # Diaktifkan → cadangan dipakai
    monkeypatch.setattr(embedding.config, "EMBEDDING_FALLBACK", "bge")
    monkeypatch.setattr(embedding, "embed_bge", lambda texts: [[0.2] * 1024])
    assert embedding.embed_query("x")[1] == "embedding_bge"


def test_backoff_bertingkat():
    sibuk = llm.LLMError("503 high demand", code=503)
    assert [llm._cooldown_seconds(sibuk, n) for n in (1, 2, 3)] == [30, 60, 120]
    assert llm._cooldown_seconds(sibuk, 20) == 600          # dibatasi 10 menit
    assert llm._cooldown_seconds(llm.LLMError("x", code=429), 1) == 60
    assert llm._cooldown_seconds(llm.LLMError("x", code=404), 1) == 1800


def test_model_menggantung_tidak_habiskan_jatah(monkeypatch):
    """Model pertama hanya boleh memakai maks. separuh sisa waktu."""
    jatah = []

    def lambat(prompt, model, timeout):
        jatah.append(timeout)
        raise llm.LLMError("timeout")

    def ok(prompt, model, timeout):
        jatah.append(timeout)
        return "jawab"

    monkeypatch.setattr(llm.config, "LLM_TOTAL_TIMEOUT", 45)
    monkeypatch.setattr(llm.config, "LLM_CALL_TIMEOUT", 30)
    monkeypatch.setattr(llm, "CHAIN", [llm.ChainEntry("p1", "a"), llm.ChainEntry("p2", "b")])
    monkeypatch.setattr(llm, "PROVIDERS", {"p1": llm.Provider(lambat, lambda: True),
                                           "p2": llm.Provider(ok, lambda: True)})
    monkeypatch.setattr(llm, "_cooldown_until", {})
    monkeypatch.setattr(llm, "_fail_count", {})
    assert llm.generate("x")[0] == "jawab"
    assert jatah[0] <= 22.5


def test_redact():
    s = redact("postgresql://senta:pw123@db:5432/x Bearer abcdef123456 /accounts/"
               + "a" * 32 + "/ai")
    assert "pw123" not in s and "abcdef123456" not in s and "a" * 32 not in s


@pytest.mark.parametrize("key, expect_auth", [("", False), ("rahasia", True)])
def test_openai_compatible_tanpa_key_tanpa_authorization(monkeypatch, key, expect_auth):
    """Provider anonim (OVHcloud tanpa token) tidak boleh mengirim 'Bearer ' kosong."""
    sent = {}

    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": "ok"}}]}

    def fake_post(url, headers, json, timeout):
        sent.update(headers)
        return Resp()

    monkeypatch.setattr(llm.requests, "post", fake_post)
    assert llm._openai_compatible("https://contoh/v1", key)("p", "m", 5) == "ok"
    assert ("Authorization" in sent) is expect_auth


def test_chain_memuat_provider_baru():
    assert {"ovhcloud", "zai", "llm7"} <= set(llm.PROVIDERS)
    assert llm.PROVIDERS["ovhcloud"].has_key()  # anonim: selalu siap
    assert any(e.provider == "ovhcloud" for e in llm.CHAIN)
