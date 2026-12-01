# API Senta (FastAPI). Tidak ada model AI di dalam image — semua AI lewat API.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # Jumlah worker uvicorn. SENGAJA 1: status circuit breaker LLM disimpan di memori
    # proses — dengan >1 worker tiap worker "belajar" sendiri & /llm/status tidak akurat.
    # Endpoint sync tetap melayani banyak request paralel lewat threadpool (40 thread).
    # Naikkan hanya setelah status breaker dipindah ke penyimpanan bersama (ROADMAP Fase 3).
    WEB_CONCURRENCY=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

RUN useradd --create-home --uid 10001 senta && chown -R senta /app
USER senta

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
