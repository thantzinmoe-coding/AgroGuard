FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 1000 user

WORKDIR /app

COPY backend/agroguard/pyproject.toml /tmp/pyproject.toml

RUN python -c "import pathlib, tomllib; data = tomllib.loads(pathlib.Path('/tmp/pyproject.toml').read_text(encoding='utf-8')); deps = [d for d in data['project']['dependencies'] if not d.lower().startswith(('torch>=', 'torch==', 'torchvision'))] + ['onnxruntime>=1.19']; pathlib.Path('/tmp/requirements.txt').write_text('\n'.join(deps) + '\n', encoding='utf-8')" \
    && pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm -f /tmp/pyproject.toml /tmp/requirements.txt

COPY --chown=user:user backend/agroguard /app/backend/agroguard
COPY --chown=user:user plant_disease_detection/app /app/plant_disease_detection/app
COPY --chown=user:user plant_disease_detection/trained_models /app/plant_disease_detection/trained_models
COPY --chown=user:user deploy /app/deploy

USER user

ENV PORT=8080 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
    CMD sh -c 'curl -fsS "http://127.0.0.1:${PORT:-8080}/health" > /dev/null || exit 1'

CMD ["python", "/app/deploy/start_combined.py"]
