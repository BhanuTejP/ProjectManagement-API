# INTERVIEW TALKING POINT: Multi-stage build keeps the final image lean —
# build dependencies (gcc, headers) are discarded in the final stage.
# Running as a non-root user (appuser) limits blast radius if the container
# is compromised.

FROM python:3.12-slim AS base

WORKDIR /app

# System deps for psycopg2 build
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc curl \
    && rm -rf /var/lib/apt/lists/*

# ── Dependency layer (cached unless requirements change) ──────────────────────
FROM base AS deps
COPY requirements/base.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# ── Final image ───────────────────────────────────────────────────────────────
FROM deps AS final

# Non-root user
RUN useradd --create-home --shell /bin/bash appuser
USER appuser

COPY --chown=appuser:appuser . /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=config.settings.development

EXPOSE 8000

CMD ["gunicorn", "config.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "4", \
     "--worker-class", "gthread", \
     "--threads", "2", \
     "--timeout", "30", \
     "--access-logfile", "-"]
