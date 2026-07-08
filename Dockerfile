# Multi-arch (linux/amd64 + linux/arm64) — built with `docker buildx`.
# Pure-Python dependency policy keeps this identical on every architecture.
FROM python:3.12-slim

RUN useradd --create-home steward
WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

USER steward

# The ledger is mounted read-write from the host (or a cloned private repo).
VOLUME /data
EXPOSE 5000

# Phase 1: serve the ledger with Fava. Later phases replace this with the
# Steward web layer (uvicorn), which embeds Fava for ledger browsing.
CMD ["fava", "--host", "0.0.0.0", "--port", "5000", "/data/main.beancount"]
