# Riset: Model AI gratis yang tersedia (1 Des 2026)

Cara cek ulang: `make llm-status`, `GET /test-provider/{provider}/{model}` (header `X-API-Key`),
daftar model gratis OpenRouter `https://openrouter.ai/api/v1/models` (filter id `:free`).
Snapshot ini cepat basi — ulangi minimal sebulan sekali.

## Metode
1. Uji live setiap model chain lama + kandidat baru lewat `/test-provider` di API produksi
   (Render; kunci provider tersimpan di sana) dengan prompt "apa itu hak tanggungan?".
2. Daftar publik OpenRouter (469 model, 14 gratis).
3. Model Gemini yang terbuka untuk key project (`GET /v1beta/models`) + uji `generateContent`.
4. Riset web (sumber di bawah).

## Hasil uji chain lama (29 model) — hanya 4 yang hidup

| Provider | Hasil | Arti |
|---|---|---|
| SambaNova | 401 Unauthorized | key tidak berlaku; status free tier diperdebatkan |
| Cerebras | 402 / 404 | free tier jadi trial berbayar ($5, 30 hari, kartu kredit) |
| NVIDIA NIM | 410 Gone (semua model) | endpoint/program gratis ditutup |
| Scaleway | 403 Forbidden | jatah 1 juta token gratis habis |
| Mistral | 400 / 402 | tidak ada API gratis lagi sejak Nov 2026 |
| OpenRouter (6 model) | hilang dari daftar | model gratis berganti |
| Groq Llama 70B/8B | 404 | dipensiunkan (Agu 2026) |
| Cloudflare Llama 70B & 8B | ✅ | |
| Gemini flash-lite-latest | ✅ | 3.5–3.8 Flash ada, sering 503 "high demand" |

## Model gratis yang hidup (diuji) — dasar `config/llm_chain.toml`

| Provider → model | Ukuran | Waktu |
|---|---|---|
| OpenRouter `nvidia/nemotron-3-ultra-550b-a55b:free` | 550B MoE | 11 dtk |
| OpenRouter `baidu/ernie-5.5-flash-preview:free` | 280B | 2 dtk |
| Gemini `gemini-3.8-flash` / `3.7` / `3.6` / `3.5-flash` | – | fluktuatif 503 |
| Groq `openai/gpt-oss-120b` | 120B | 2 dtk |
| Cloudflare `@cf/openai/gpt-oss-120b` | 120B | hidup, format respons beda (belum diaktifkan) |
| Cloudflare `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | 70B | 14 dtk |
| OpenRouter `google/gemma-4-31b-it:free` | 31B | 429 saat uji |
| Groq `qwen/qwen3.8-27b` | 27B | 2 dtk |
| OpenRouter `openrouter/free` (router acak) | – | 8 dtk |
| Groq `openai/gpt-oss-20b` | 20B | 2 dtk |
| Gemini `flash-lite-latest` / `3.5-flash-lite` / `3.1-flash-lite` | – | ✅ |
| Cloudflare `@cf/meta/llama-3.1-8b-instruct` | 8B | 4 dtk |

Juga tersedia di key Gemini tapi kena kuota free tier (429): `gemini-4-*`, `gemini-3.1-pro-preview`,
`gemini-pro-latest`. `gemini-2.5-*` sudah tidak bisa dipakai project baru (404).

## Provider gratis lain (belum punya key)
- **Layak dicoba:** Z.ai/Zhipu (GLM-4.7-Flash, GLM-4.5-Flash — gratis dari pembuat model, server China),
  LLM7.io (DeepSeek-V4, GLM-5.3-Flash; 60 RPM), Kilo Code gateway, OpenCode Zen (agregator).
- **Hanya untuk ekor chain:** OVHcloud (tanpa key, 2 RPM), Chutes (status gratis diperdebatkan).
- **Jangan:** Cohere trial & ModelScope (lisensi non-komersial), GitHub Models (dipensiunkan Jul 2026),
  trial berbatas waktu (Cerebras, Alibaba, AI21, Nebius, dll.) — pasti mati setelah kredit habis.
- Agregator kecil sering tidak mencantumkan ketentuan data/SLA → taruh di ekor chain.

## Embedding
- Gemini `gemini-embedding-001` ✅ (768) dan `gemini-embedding-2` ✅ (768, baru).
- Cloudflare `@cf/baai/bge-m3` — dokumentasi resmi: zero data retention, $0.012/1M token input
  (masuk jatah gratis harian Workers AI). Dipilih sebagai cadangan (ADR-0003).
- NVIDIA bge-m3: tidak terkonfirmasi gratis + API NVIDIA 410 → dicoret.
- Voyage AI (200M token sekali), Jina (10M token sekali) — kuota sekali pakai, bukan pilihan permanen.

## Sumber
- [OpenRouter models API](https://openrouter.ai/api/v1/models)
- [awesome-freellm-apis (diperbarui 30 Nov 2026)](https://github.com/open-free-llm-api/awesome-freellm-apis)
- [Plugsky — Free LLM API Limits (Nov 2026)](https://plugsky.com/free-llm-api)
- [OpenRouter — Free LLM APIs compared](https://openrouter.ai/blog/tutorials/free-llm-apis-compared/)
- [Free LLM API rate limits by provider](https://freellmapi.co/free-llm-api-rate-limits)
- [Cloudflare Workers AI — bge-m3](https://developers.cloudflare.com/workers-ai/models/bge-m3/)
- [NVIDIA build — bge-m3](https://build.nvidia.com/baai/bge-m3/modelcard)
- Repo `cheahjs/free-llm-api-resources` yang dulu populer sudah 404.
