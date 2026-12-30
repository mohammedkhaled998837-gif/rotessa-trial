# One stage is enough: Rotessa is a single Python package with one dependency,
# so a builder stage would only copy the same files twice.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ROTESSA_DB=/data/rotessa.db

WORKDIR /app

COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir uv==0.13.14 \
 && uv sync --locked --no-dev --no-editable \
 && ln -s /app/.venv/bin/rotessa /usr/local/bin/rotessa \
 && mkdir -p /data \
 && useradd --uid 10001 --create-home rotessa \
 && chown -R rotessa:rotessa /data /app

USER 10001

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD ["rotessa", "diag", "health"]

ENTRYPOINT ["rotessa"]
CMD ["--help"]
