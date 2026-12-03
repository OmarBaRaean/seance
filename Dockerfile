# Séance engine: GnuCOBOL + Python in one image.
# CI tests this exact image, so cobc is the same in CI and production.
# Day 12: pin the base image to a digest, e.g. python:3.12-slim-bookworm@sha256:...
FROM python:3.12-slim-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends gnucobol gcc libc6-dev \
 && rm -rf /var/lib/apt/lists/*

# Run as an unprivileged user; the ghost runner adds its own limits on top.
RUN useradd --create-home --uid 10001 seance
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=seance:seance . .
USER seance

ENV PYTHONUNBUFFERED=1 \
    SEANCE_CACHE=/tmp/seance-cache

# Default: the engine API (board + seance-mcp at /mcp). Render sets $PORT.
# Smoke test instead: docker run --rm seance-engine python -m engine.ghost programs/hello/hello.cbl
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn engine.api:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
