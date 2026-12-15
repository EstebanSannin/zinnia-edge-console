# Build context: repository root.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY console/pyproject.toml ./
COPY console/edge_console ./edge_console
RUN pip install ".[zinnia]"
COPY frontend ./frontend

ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION} \
    STATIC_DIR=/app/frontend

USER 1000
CMD ["edge-console"]
