# INTERVIEW TALKING POINT: Versioned URL namespaces allow v1 and v2 to coexist.
# /metrics is excluded from auth — Prometheus scrapes it on a private network.

from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from django_prometheus import exports as prometheus_exports
from core.health import HealthCheckView

urlpatterns = [
    path("admin/", admin.site.urls),

    # ── API v1 ────────────────────────────────────────────────────────────────
    path("api/v1/", include([
        path("auth/", include("apps.users.urls.auth")),
        path("users/", include("apps.users.urls.users")),
        path("projects/", include("apps.projects.urls")),
        path("tasks/", include("apps.tasks_app.urls")),
        path("flags/", include("apps.flags.urls")),
        path("logs/", include("core.urls")),

        # JWT token endpoints
        path("token/", include("apps.users.urls.token")),
    ])),

    # ── API v2 (skeleton — backward-compatible additions) ─────────────────────
    path("api/v2/", include([
        path("projects/", include("apps.projects.urls_v2")),
    ])),

    # ── OpenAPI schema ────────────────────────────────────────────────────────
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),

    # ── Observability ─────────────────────────────────────────────────────────
    path("metrics", prometheus_exports.ExportToDjangoView, name="prometheus-metrics"),
    path("health/", HealthCheckView.as_view(), name="health-check"),
]
