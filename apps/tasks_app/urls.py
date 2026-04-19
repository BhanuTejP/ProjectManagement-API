from django.urls import path
from .views import TaskListCreateView, TaskDetailView

urlpatterns = [
    # Standalone task access (cross-project)
    path("<uuid:pk>/", TaskDetailView.as_view(), name="task-detail"),
]

# Nested under projects: /api/v1/projects/<project_pk>/tasks/
project_task_urlpatterns = [
    path("", TaskListCreateView.as_view(), name="task-list"),
    path("<uuid:pk>/", TaskDetailView.as_view(), name="task-detail-nested"),
]
