# syntax=docker/dockerfile:1.7

# ---------------------------------------------------------------------------
# Stage 1: Dependency builder — builds an isolated venv with ONNX Runtime
# (swapping heavy PyTorch wheels for lean onnxruntime for production images)
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    VENV_PATH=/opt/venv

RUN python -m venv "${VENV_PATH}"
ENV PATH="${VENV_PATH}/bin:${PATH}"

WORKDIR /build

COPY backend/agroguard/pyproject.toml /tmp/pyproject.toml

RUN python -c "import pathlib, tomllib; data = tomllib.loads(pathlib.Path('/tmp/pyproject.toml').read_text(encoding='utf-8')); deps = [d for d in data['project']['dependencies'] if not d.lower().startswith(('torch>=', 'torch==', 'torchvision'))] + ['onnxruntime>=1.19']; pathlib.Path('/tmp/requirements.txt').write_text('\n'.join(deps) + '\n', encoding='utf-8')" \
    && pip install --upgrade pip \
    && pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm -f /tmp/pyproject.toml /tmp/requirements.txt


# ---------------------------------------------------------------------------
# Stage 2: Minimal runtime base shared by standalone and combined targets
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS runtime-base

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 libgomp1 curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 user

COPY --from=builder /opt/venv /opt/venv

ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY --chown=user:user docker/entrypoint.sh /app/docker/entrypoint.sh
RUN sed -i 's/\r$//' /app/docker/entrypoint.sh && chmod +x /app/docker/entrypoint.sh


# ---------------------------------------------------------------------------
# Stage 3: Standalone AgroGuard API target (used by compose.yaml `api`)
# ---------------------------------------------------------------------------
FROM runtime-base AS api

COPY --chown=user:user backend/agroguard /app/backend/agroguard

USER user

WORKDIR /app/backend/agroguard

ENV PYTHONPATH=/app/backend/agroguard/src \
    AGROGUARD_ENTRYPOINT_MIGRATE=true \
    PORT=8000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT:-8000}/health/live" > /dev/null || exit 1

ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]


# ---------------------------------------------------------------------------
# Stage 4: Standalone Plant Disease API target (used by compose.yaml `disease-api`)
# ---------------------------------------------------------------------------
FROM runtime-base AS disease-api

COPY --chown=user:user plant_disease_detection/src /app/plant_disease_detection/src
COPY --chown=user:user plant_disease_detection/trained_models /app/plant_disease_detection/trained_models
COPY --chown=user:user plant_disease_detection/pyproject.toml /app/plant_disease_detection/pyproject.toml

USER user

WORKDIR /app/plant_disease_detection

ENV PYTHONPATH=/app/plant_disease_detection/src \
    PORT=8001

EXPOSE 8001

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT:-8001}/health/live" > /dev/null || exit 1

ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]


# ---------------------------------------------------------------------------
# Stage 5 (default): Combined production container for Railway
# Runs Alembic migrations + supervises :8000 (API), :8001 (Disease), :$PORT (Proxy)
# ---------------------------------------------------------------------------
FROM runtime-base AS combined

COPY --chown=user:user backend/agroguard /app/backend/agroguard
COPY --chown=user:user plant_disease_detection/src /app/plant_disease_detection/src
COPY --chown=user:user plant_disease_detection/trained_models /app/plant_disease_detection/trained_models
COPY --chown=user:user plant_disease_detection/pyproject.toml /app/plant_disease_detection/pyproject.toml
COPY --chown=user:user deploy /app/deploy

USER user

ENV PORT=8080

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
    CMD sh -c 'curl -fsS "http://127.0.0.1:${PORT:-8080}/health" > /dev/null || exit 1'

ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["python", "/app/deploy/start_combined.py"]
