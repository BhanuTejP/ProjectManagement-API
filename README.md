# pm-api — Project Management Platform · Django REST Framework

## Quick start (Docker — recommended)

```bash
cp .env.example .env
docker compose up --build
```

| Service      | URL                          |
|-------------|-------------------------------|
| API          | http://localhost:8000         |
| API Docs     | http://localhost:8000/api/docs/|
| Health check | http://localhost:8000/health/ |
| Prometheus   | http://localhost:9090         |
| Grafana      | http://localhost:3001  (admin/admin) |
| Jaeger UI    | http://localhost:16686        |
| MinIO UI     | http://localhost:9001  (minioadmin/minioadmin) |

## Quick start (local)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements/base.txt
cp .env.example .env          # edit DB/Redis if needed
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Run tests

```bash
pytest
```

## Key architecture decisions

| Concern | Decision | Why |
|---|---|---|
| Auth | JWT access in memory, refresh in HttpOnly cookie | XSS cannot steal refresh token |
| Token rotation | Blacklist old refresh on every use | Stolen token invalidated immediately |
| IDOR prevention | Queryset filters by `request.user` | Object never fetched, then checked |
| Soft delete | `is_deleted` flag + custom Manager | Audit trails + compliance |
| Pagination | Cursor-based (not offset) | O(log n) at any depth; no page drift |
| Idempotency | Redis-backed `Idempotency-Key` header | Safe POST retries |
| Tracing | OpenTelemetry → Jaeger (dev) / any OTLP (prod) | Vendor-neutral |
| Metrics | Prometheus + custom business counters | Product-level visibility |
| Background jobs | Celery + Redis + beat | Async report generation |
| Race conditions | `select_for_update()` inside `atomic()` | Serialised concurrent writes |

## Swapping the trace backend (prod)

Change one environment variable:

```bash
# Datadog
OTEL_EXPORTER_OTLP_ENDPOINT=https://otlp.datadoghq.com
OTEL_EXPORTER_OTLP_HEADERS=DD-API-KEY=<key>

# New Relic
OTEL_EXPORTER_OTLP_ENDPOINT=https://otlp.nr-data.net
OTEL_EXPORTER_OTLP_HEADERS=api-key=<key>
```

Zero code changes required — that is the OpenTelemetry value proposition.
