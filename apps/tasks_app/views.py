# INTERVIEW TALKING POINT: select_for_update() acquires a row-level lock
# inside atomic(). If two requests try to mark the same task DONE simultaneously,
# the second blocks until the first commits, then sees the already-updated row.
# Without this, both reads see status=TODO and both writes succeed — a lost update.

from django.db import transaction
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema

from apps.projects.models import Project
from core.metrics import task_completion_duration_seconds
from .models import Task
from .serializers import TaskSerializer, TaskCreateSerializer
import time


class TaskListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        return TaskCreateSerializer if self.request.method == "POST" else TaskSerializer

    def get_queryset(self):
        project_pk = self.kwargs["project_pk"]
        user = self.request.user
        # Ensure user can access this project (owner or member)
        project = (
            Project.objects.filter(owner=user) | Project.objects.filter(members=user)
        ).filter(pk=project_pk).first()

        if not project:
            return Task.objects.none()

        return Task.objects.filter(project=project).select_related("assigned_to")

    def perform_create(self, serializer):
        project_pk = self.kwargs["project_pk"]
        user = self.request.user
        project = (
            Project.objects.filter(owner=user) | Project.objects.filter(members=user)
        ).filter(pk=project_pk).first()

        if not project:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied

        serializer.save(project=project)


class TaskDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        return TaskSerializer

    def get_queryset(self):
        user = self.request.user
        accessible_projects = (
            Project.objects.filter(owner=user) | Project.objects.filter(members=user)
        ).values_list("id", flat=True)
        return Task.objects.filter(project__in=accessible_projects)

    @extend_schema(summary="Update task (with race-condition protection)")
    def patch(self, request, *args, **kwargs):
        with transaction.atomic():
            # select_for_update() locks the row until the transaction commits.
            # Concurrent PATCH on the same task will queue behind this lock.
            task = (
                self.get_queryset()
                .select_for_update()
                .filter(pk=kwargs["pk"])
                .first()
            )

            if not task:
                return Response(status=status.HTTP_404_NOT_FOUND)

            previous_status = task.status
            serializer = self.get_serializer(task, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()

            # Track task completion duration for Prometheus
            if request.data.get("status") == "DONE" and previous_status != "DONE":
                duration = (task.updated_at - task.created_at).total_seconds()
                task_completion_duration_seconds.labels(
                    project_id=str(task.project_id)
                ).observe(duration)

            return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        obj.delete()  # soft-delete
        return Response(status=status.HTTP_204_NO_CONTENT)
