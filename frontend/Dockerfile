# syntax=docker/dockerfile:1
# Combined Flask + integration overlay image (build context: repository root).
ARG PYTHON_IMAGE=python:3.12.12-slim-trixie
FROM ${PYTHON_IMAGE} AS builder
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential pkg-config libpq-dev libffi-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY frontend/requirements.txt ./
RUN python -m venv /opt/venv && /opt/venv/bin/pip install -r requirements.txt

FROM ${PYTHON_IMAGE} AS runtime
ENV PATH="/opt/venv/bin:${PATH}" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    SMS_ENV=production GUNICORN_CMD_ARGS="" TMPDIR=/tmp
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates fonts-noto-core libpango-1.0-0 libpangocairo-1.0-0 \
        libpangoft2-1.0-0 libharfbuzz0b libharfbuzz-subset0 libfontconfig1 libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin appuser
COPY --from=builder /opt/venv /opt/venv
WORKDIR /workspace/frontend
COPY SMS_Thesis_V2/app/ /workspace/SMS_Thesis_V2/app/
COPY SMS_Thesis_V2/migrations/ /workspace/SMS_Thesis_V2/migrations/
COPY frontend/frontend_app.py frontend/production.py frontend/ui_context.py ./
COPY frontend/integration/ ./integration/
COPY frontend/templates/ ./templates/
COPY frontend/static/ ./static/
USER appuser:appuser
EXPOSE 8000
CMD ["gunicorn", "--workers", "4", "--bind", "0.0.0.0:8000", "--forwarded-allow-ips=", "--timeout", "45", "--graceful-timeout", "30", "--limit-request-line", "4094", "--limit-request-fields", "50", "--limit-request-field_size", "8190", "production:app"]
