# ==============================================================================
# TEMPLATE DOCKERFILE - PENDING DEVELOPER INTEGRATION
# ==============================================================================
# This Dockerfile is a multi-stage production template for the backend team.
# It depends on application code and dependency manifests that developers will
# add (e.g., requirements.txt / pyproject.toml and app/main.py).
# Do not expect a full application image build until those files are committed.
# ==============================================================================

# Stage 1: Dependency builder
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# TODO (Developers): Add requirements.txt (or pyproject.toml) and uncomment below.
# COPY requirements.txt .
# RUN pip install --upgrade pip && pip install -r requirements.txt

# Stage 2: Non-root runtime
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 1001 appgroup \
    && useradd --system --uid 1001 --gid appgroup --create-home appuser

COPY --from=builder /opt/venv /opt/venv
COPY --chown=appuser:appgroup app ./app
COPY --chown=appuser:appgroup migrations ./migrations

USER appuser

EXPOSE 8000

# TODO (Developers): Replace placeholder CMD once app/main.py and uvicorn are added.
# CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
CMD ["python", "--version"]
