# INTERVIEW TALKING POINT: /api/v2/ runs alongside /api/v1/ — no big-bang
# migration. The frontend migrates endpoints one at a time. Once all clients
# are on v2, v1 gets a Sunset header and is removed months later.

from django.urls import path
from .views import ProjectListCreateView, ProjectDetailView

# v2 reuses v1 views for now; as v2 adds fields/behaviour the views diverge.
urlpatterns = [
    path("", ProjectListCreateView.as_view(), name="project-list-v2"),
    path("<uuid:pk>/", ProjectDetailView.as_view(), name="project-detail-v2"),
]
