# Receives structured logs from the Angular global ErrorHandler and
# the Web Vitals PerformanceObserver service.

import logging
from django.urls import path
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

fe_logger = logging.getLogger("frontend")


@method_decorator(csrf_exempt, name="dispatch")
class FrontendLogView(View):
    def post(self, request):
        import json
        try:
            payload = json.loads(request.body)
        except Exception:
            return JsonResponse({"error": "invalid json"}, status=400)

        fe_logger.info(
            payload.get("event", "frontend_log"),
            extra={
                "message": payload.get("message", ""),
                "stack": payload.get("stack", ""),
                "url": payload.get("url", ""),
                "metric": payload.get("metric", ""),
                "value": payload.get("value", ""),
                "user_agent": payload.get("user_agent", ""),
            },
        )
        return JsonResponse({"ok": True}, status=202)


urlpatterns = [
    path("", FrontendLogView.as_view(), name="frontend-logs"),
]
