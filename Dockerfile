# syntax=docker/dockerfile:1
# Prepzy Check: one image for the app and the public site (same ASGI process).
#   docker build -t prepzy-check .
# Runs as a non-root user, one uvicorn worker per container (in-process metrics and rate limits are per
# process; scale by adding containers). TLS is terminated by the load balancer.

FROM python:3.12-slim AS build
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
WORKDIR /build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
# Hash-pinned: a tampered or unexpected package fails the build. Regenerate with
#   uv pip compile requirements-prod.in --generate-hashes --universal --python-version 3.12 -o requirements.lock
COPY requirements.lock ./
RUN pip install --require-hashes --no-deps -r requirements.lock

FROM python:3.12-slim AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app/src:/app \
    PATH="/opt/venv/bin:$PATH" \
    PREPZY_LOG_FORMAT=json
RUN groupadd --system --gid 10001 prepzy \
 && useradd --system --uid 10001 --gid prepzy --home-dir /nonexistent --shell /usr/sbin/nologin prepzy \
 && mkdir -p /data && chown prepzy:prepzy /data
COPY --from=build /opt/venv /opt/venv
WORKDIR /app
COPY pyproject.toml requirements.txt requirements-prod.in release_record.json ./
COPY src ./src
COPY cartridges ./cartridges
COPY content ./content
COPY web ./web
COPY whitelabel ./whitelabel
COPY doubt_solver_app ./doubt_solver_app
COPY scripts ./scripts
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=30s --retries=3 \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).status == 200 else 1)"]
# Apply database migrations as a separate release step (see docs/42): python -m prepzy_check.migrate up
CMD ["uvicorn", "prepzy_check.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", \
     "--no-proxy-headers", "--no-server-header", "--no-access-log", "--timeout-graceful-shutdown", "25"]
