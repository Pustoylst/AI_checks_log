# syntax=docker/dockerfile:1

# Directum Log Analyzer: FastAPI + локальная Ollama (вне контейнера/в sidecar).
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# tini — корректная обработка сигналов; curl — удобно для отладки.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tini curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY static ./static
COPY tools ./tools

# Непривилегированный пользователь и каталоги для кэша RAG и состояния CI.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data/localappdata /data/agent-ci-runtime /logs \
    && chown -R appuser:appuser /app /data /logs

USER appuser

# Пути внутри контейнера. OLLAMA_BASE_URL обязан указывать на localhost:
# в docker-compose приложение делит сетевой namespace с контейнером Ollama.
ENV LOCALAPPDATA=/data/localappdata \
    CI_STATE_DIR=/data/agent-ci-runtime \
    DIRECTUM_DOCS_PATH=/docs \
    LOG_SHARE_PATH=/logs \
    OLLAMA_BASE_URL=http://127.0.0.1:11434

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3).status == 200 else 1)"

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python", "-m", "uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000"]
