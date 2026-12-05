# Multi-stage serving image.
# Stage 1 builds the Vite React 18 frontend; Stage 2 installs pinned Python serving
# dependencies, pre-caches quantized FastEmbed ONNX weights, copies backend/app +
# validated ML and FAISS RAG artifacts, and serves via Uvicorn.
#   docker build -t placement .
#   docker run --rm -p 8000:8000 placement
FROM node:22-slim AS frontend-builder

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi
COPY frontend/tsconfig.json frontend/vite.config.ts frontend/index.html ./
COPY frontend/public/ ./public/
COPY frontend/src/ ./src/
RUN npm run build


FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    CAREER_BHAIYA_DEMO_MODE=true \
    PLACEMENT_STRICT_STARTUP=1 \
    FASTEMBED_CACHE_PATH=/app/artifacts/fastembed_cache \
    MENTOR_EMBEDDING_LOCAL_ONLY=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    PORT=8000

WORKDIR /app

# Install exact tested serving package versions.
COPY backend/requirements.txt backend/constraints.txt ./
RUN pip install -r requirements.txt -c constraints.txt

# Only what serving needs: no dataset, notebook, tests, docs, or training code (see .dockerignore).
COPY backend/app/ ./app/
COPY backend/knowledge/ ./knowledge/
COPY backend/artifacts/metadata.json backend/artifacts/placement_full.joblib backend/artifacts/placement_early.joblib ./artifacts/
COPY backend/artifacts/mentor_index/ ./artifacts/mentor_index/
COPY --from=frontend-builder /frontend/dist ./frontend/dist

# Pre-cache quantized BAAI/bge-small-en-v1.5 ONNX weights offline so runtime never fetches HuggingFace Hub.
RUN python -c "from fastembed import TextEmbedding; list(TextEmbedding('BAAI/bge-small-en-v1.5', cache_dir='/app/artifacts/fastembed_cache').embed(['career readiness']))"

# Fail the BUILD if the baked-in artifacts are not valid for this environment. Read-only check; no training.
RUN python -m app.ml.artifacts
RUN python -c "from app.mentor.retriever import create_default_retriever; r=create_default_retriever(); assert r.available and r.retrieve('SQL interview preparation').sources, 'Packaged career index or embedding weights unavailable'"

# Run as an unprivileged user; code and artifacts are read-only, so nothing can be written at runtime.
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser \
    && chmod -R a-w /app
RUN mkdir -p /var/lib/career-bhaiya && chown 10001:10001 /var/lib/career-bhaiya
ENV CAREER_BHAIYA_DB_PATH=/var/lib/career-bhaiya/workspace.db
VOLUME ["/var/lib/career-bhaiya"]
USER 10001:10001

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import os, sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT', '8000'), timeout=4).status == 200 else 1)"]

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
