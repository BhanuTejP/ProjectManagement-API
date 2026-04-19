# INTERVIEW TALKING POINT: Business-level metrics make Grafana dashboards
# useful to product teams — project_created_total shows growth rate;
# task_completion_duration_seconds shows if users are getting value.

from prometheus_client import Counter, Histogram

project_created_total = Counter(
    "project_created_total",
    "Total number of projects created",
    labelnames=["owner_role"],
)

task_completion_duration_seconds = Histogram(
    "task_completion_duration_seconds",
    "Seconds from task creation to completion",
    buckets=[60, 300, 900, 3600, 86400, 604800],
    labelnames=["project_id"],
)

api_errors_total = Counter(
    "api_request_errors_total",
    "Total API errors by endpoint and status code",
    labelnames=["endpoint", "status_code"],
)
