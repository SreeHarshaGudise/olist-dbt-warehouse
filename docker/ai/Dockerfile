# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    DBT_PROFILES_DIR=/app/dbt \
    GCP_KEYFILE=/secrets/gcp-key.json \
    GOOGLE_APPLICATION_CREDENTIALS=/secrets/gcp-key.json

WORKDIR /app
COPY requirements-ai.txt .

# Cache mount: downloaded wheels survive a failed build, so a retry resumes
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --retries 10 -r requirements-ai.txt
