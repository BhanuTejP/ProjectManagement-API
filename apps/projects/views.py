# INTERVIEW TALKING POINT: get_queryset() filters by owner OR membership —
# never fetch-then-check. An object outside the queryset returns 404,
# not 403, so even the existence of the object is not revealed.

from django.db import transaction
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, OpenApiParameter
from drf_spectacular.types import OpenApiTypes

from apps.users.permissions import IsProjectOwner, IsProjectMember
from .models import Project
from .serializers import ProjectSerializer, ProjectCreateSerializer
from .pagination import ProjectCursorPagination


class ProjectListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = ProjectCursorPagination

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ProjectCreateSerializer
        return ProjectSerializer

    def get_queryset(self):
        # INTERVIEW TALKING POINT: The queryset itself enforces access control.
        # No project owned by another user and not shared with request.user
        # will ever appear in this queryset — making IDOR structurally impossible.
        user = self.request.user
        return (
            Project.objects.filter(
                owner=user
            ) | Project.objects.filter(
                members=user
            )
        ).distinct().select_related("owner").prefetch_related("members")

    @extend_schema(
        summary="List accessible projects",
        parameters=[
            OpenApiParameter("cursor", OpenApiTypes.STR, description="Pagination cursor"),
            OpenApiParameter("status", OpenApiTypes.STR, description="Filter by status"),
        ],
        responses={200: ProjectSerializer(many=True)},
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Create a project",
        request=ProjectCreateSerializer,
        responses={201: ProjectSerializer},
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save()


class ProjectDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated, IsProjectMember]

    def get_serializer_class(self):
        return ProjectSerializer

    def get_queryset(self):
        user = self.request.user
        return (
            Project.objects.filter(owner=user)
            | Project.objects.filter(members=user)
        ).distinct().select_related("owner")

    @extend_schema(summary="Get project detail", responses={200: ProjectSerializer})
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Update project", responses={200: ProjectSerializer})
    def patch(self, request, *args, **kwargs):
        # Only owner can update
        obj = self.get_object()
        if obj.owner != request.user and request.user.role != "ADMIN":
            return Response(status=status.HTTP_403_FORBIDDEN)
        return super().partial_update(request, *args, **kwargs)

    @extend_schema(summary="Soft-delete a project")
    def delete(self, request, *args, **kwargs):
        # Only owner or admin can delete
        obj = self.get_object()
        if obj.owner != request.user and request.user.role != "ADMIN":
            return Response(status=status.HTTP_403_FORBIDDEN)
        obj.delete()  # soft-delete via SoftDeleteMixin
        return Response(status=status.HTTP_204_NO_CONTENT)
