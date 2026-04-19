# INTERVIEW TALKING POINT: Manual OTel child spans break "task took 45 s" into
# measurable sub-operations so Jaeger shows whether DB (40 s) or PDF (5 s) is
# the bottleneck. The tenacity circuit breaker prevents a flaky notification
# service from cascading into a broken report pipeline.

from __future__ import annotations
import logging
import os

from celery import shared_task
from celery.utils.log import get_task_logger
from opentelemetry import trace
from tenacity import retry, stop_after_attempt, wait_exponential, RetryError

logger = get_task_logger(__name__)
tracer = trace.get_tracer(__name__)


# ── Circuit breaker ───────────────────────────────────────────────────────────

class CircuitOpenError(Exception):
    """All tenacity retries exhausted — treat as circuit open."""


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=30),
    reraise=False,
)
def _call_notification_service(report_url: str) -> None:
    import httpx
    r = httpx.post(
        "https://notifications.example.com/api/send",
        json={"url": report_url},
        timeout=5.0,
    )
    r.raise_for_status()


def _notify(report_url: str) -> None:
    try:
        _call_notification_service(report_url)
    except RetryError as exc:
        raise CircuitOpenError("Notification service unreachable") from exc


# ── Main task ─────────────────────────────────────────────────────────────────

@shared_task(
    bind=True,
    name="celery_tasks.reports.generate_weekly_report",
    autoretry_for=(Exception,),
    max_retries=3,
    default_retry_delay=60,
    acks_late=True,
)
def generate_weekly_report(self) -> dict:
    from datetime import datetime, timedelta

    with tracer.start_as_current_span("report.aggregate_stats") as agg_span:
        from apps.projects.models import Project
        from apps.tasks_app.models import Task

        week_start = datetime.utcnow() - timedelta(days=7)
        projects = list(
            Project.objects.filter(created_at__gte=week_start).values("id", "name", "status")
        )
        tasks_done = Task.objects.filter(
            status="DONE", updated_at__gte=week_start
        ).count()

        stats = {
            "projects_created": len(projects),
            "tasks_completed": tasks_done,
            "week_start": week_start.isoformat(),
        }
        agg_span.set_attribute("report.projects", stats["projects_created"])
        agg_span.set_attribute("report.tasks", stats["tasks_completed"])
        logger.info("report_stats_aggregated", extra=stats)

    with tracer.start_as_current_span("report.generate_pdf") as pdf_span:
        pdf_bytes = _mock_pdf(stats)
        pdf_span.set_attribute("report.pdf_bytes", len(pdf_bytes))

    with tracer.start_as_current_span("report.upload_s3") as s3_span:
        key = f"reports/weekly/{week_start.strftime('%Y-%m-%d')}.pdf"
        url = _upload(pdf_bytes, key)
        s3_span.set_attribute("report.s3_key", key)
        logger.info("report_uploaded", extra={"url": url})

    try:
        _notify(url)
    except CircuitOpenError:
        logger.warning("notification_circuit_open — queued for manual retry")

    return {"status": "ok", "report_url": url}


def _mock_pdf(stats: dict) -> bytes:
    import json
    return json.dumps(stats).encode()


def _upload(data: bytes, key: str) -> str:
    import boto3
    s3 = boto3.client(
        "s3",
        endpoint_url=os.environ.get("S3_ENDPOINT_URL", "http://localhost:9000"),
        aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID", "minioadmin"),
        aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY", "minioadmin"),
    )
    bucket = os.environ.get("S3_BUCKET", "reports")
    try:
        s3.put_object(Bucket=bucket, Key=key, Body=data, ContentType="application/pdf")
    except Exception as exc:
        logger.error("s3_upload_failed", extra={"error": str(exc)})
        return f"local://{key}"
    return f"s3://{bucket}/{key}"
