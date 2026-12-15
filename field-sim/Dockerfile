# Build context: repository root.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY field-sim/pyproject.toml ./
COPY field-sim/field_sim ./field_sim
RUN pip install .

USER 1000
EXPOSE 5020
CMD ["field-sim"]
