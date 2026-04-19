# INTERVIEW TALKING POINT: Load balancers poll /health/. healthy/degraded both
# return 200 so traffic keeps flowing. Only unhealthy returns 503 to pull the
# instance from rotation. Distinguish degraded (page on-call) from unhealthy
# (stop sending traffic) — treating them the same causes unnecessary outages.

import logging
from django.http import JsonResponse
from django.views import View
from django.db import connection, OperationalError as DbOperationalError
from django.core.cache import cache
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

logger = logging.getLogger(__name__)


@method_decorator(csrf_exempt, name="dispatch")
class HealthCheckView(View):
    def get(self, request):
        checks = {
            "db": self._check_db(),
            "cache": self._check_cache(),
            "worker": self._check_worker(),
        }

        failed = [k for k, v in checks.items() if not v.startswith("ok")]

        if not failed:
            overall, http_code = "healthy", 200
        elif len(failed) < len(checks):
            overall, http_code = "degraded", 200   # keep traffic; page on-call
        else:
            overall, http_code = "unhealthy", 503  # pull from LB rotation

        if overall != "healthy":
            logger.warning("health_check_%s" % overall, extra={"failed": failed})

        return JsonResponse({"status": overall, "checks": checks}, status=http_code)

    @staticmethod
    def _check_db() -> str:
        try:
            with connection.cursor() as c:
                c.execute("SELECT 1")
            return "ok"
        except DbOperationalError as exc:
            return f"error: {exc}"

    @staticmethod
    def _check_cache() -> str:
        try:
            cache.set("health_ping", "pong", timeout=5)
            return "ok" if cache.get("health_ping") == "pong" else "error: bad pong"
        except Exception as exc:
            return f"error: {exc}"

    @staticmethod
    def _check_worker() -> str:
        # INTERVIEW TALKING POINT: inspect().active() adds ~1 s latency.
        # Cache worker status for 10 s in Redis to amortise the broadcast cost
        # when the LB polls every 5 s.
        cached = cache.get("health_worker_status")
        if cached:
            return cached
        try:
            from config.celery import app as celery_app
            resp = celery_app.control.inspect(timeout=1.5).active()
            result = "ok" if resp else "error: no workers responded"
        except Exception as exc:
            result = f"error: {exc}"
        cache.set("health_worker_status", result, timeout=10)
        return result
