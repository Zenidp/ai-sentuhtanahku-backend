# Riset: Kandidat model tambahan dari provider yang sudah punya key (1 Des 2026, sore)

Lanjutan dari [2026-12-01-model-ai-gratis.md](2026-12-01-model-ai-gratis.md). Tujuan: memperbanyak
fallback chain tanpa key baru. Prompt uji: "Jawab singkat 2 kalimat dalam Bahasa Indonesia: apa itu
hak tanggungan atas tanah?"

## Temuan teknis
- **Cloudflare punya endpoint OpenAI-compatible** `/accounts/{id}/ai/v1/chat/completions` yang
  jalan untuk semua model teks — termasuk `gpt-oss-*` yang di `/ai/run` formatnya berbeda.
  Provider `cloudflare` di `app/llm.py` dipindah ke endpoint ini.
- `@cf/meta/llama-3.1-8b-instruct` → **410 deprecated** di endpoint baru (masih jalan di `/ai/run`).
- Model *reasoning* (Gemma 4, Qwen 3.8, GLM-4.7 di Cloudflare; Nemotron 3.5 di OpenRouter) membalas
  **konten kosong bila `max_tokens` kecil** (400) — token habis untuk "berpikir". Dengan 2048
  (nilai produksi) jawabannya keluar, tapi lebih lambat.
- Groq tidak punya model teks baru (sisanya Arab 7B, prompt-guard, whisper, TTS).

## Hasil (max_tokens 2048 untuk model reasoning)
| Provider → model | Waktu | Hasil | Keputusan |
|---|---|---|---|
| Cloudflare `@cf/openai/gpt-oss-120b` | 1.4–1.9 dtk | ✅ | masuk (tier 2) |
| Cloudflare `@cf/meta/llama-4-scout-17b-16e-instruct` | 2.3–3 dtk | ✅ | masuk (tier 2) |
| Cloudflare `@cf/aisingapore/gemma-sea-lion-v4-27b-it` | 1.1–1.4 dtk | ✅ dilatih khusus bahasa Asia Tenggara | masuk (tier 3), kandidat naik setelah evaluasi |
| OpenRouter `nvidia/nemotron-3.5-super-vl:free` | 5–7 dtk | ✅ | masuk (tier 3) |
| Cloudflare `@cf/mistralai/mistral-small-3.1-24b-instruct` | 1.3–2.3 dtk | ✅ | masuk (tier 3) |
| OpenRouter `nvidia/nemotron-3.5-lightning:free` | 6 dtk | ✅ | masuk (tier 3) |
| Cloudflare `@cf/qwen/qwen3.8-27b` | 14 dtk | ✅ lambat | masuk (ekor tier 3) |
| Cloudflare `@cf/google/gemma-4-26b-a4b-it` | 17 dtk | ✅ lambat | masuk (ekor tier 3) |
| Cloudflare `@cf/openai/gpt-oss-20b` | 1.9 dtk | ✅ | masuk (tier 4) |
| Cloudflare `@cf/zai-org/glm-4.7-flash` | 29 dtk | ✅ terlalu lambat | nonaktif (> jatah 20 dtk) |
| OpenRouter `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | 4 dtk | ❌ jawaban keliru | nonaktif |
| Cloudflare `deepseek-v4.1-flash`, `glm-5.3`, `inkling-2-small` | – | 403 Workers Paid | nonaktif |
| Cloudflare `@cf/cloudflare/clairic` | – | 400 (bukan model chat) | tidak dipakai |

Hasil: chain aktif **15 → 22 model**, 4 provider (OpenRouter, Gemini, Groq, Cloudflare).

## Menunggu key baru (👤)
Z.ai (GLM-4.7-Flash langsung — mungkin lebih cepat dari via Cloudflare), LLM7.io (DeepSeek-V4,
GLM-5.3), 2–4 key Gemini dari project Google berbeda.
