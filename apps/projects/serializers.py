# INTERVIEW TALKING POINT: @extend_schema decorates every endpoint with
# request/response examples so drf-spectacular generates a complete OpenAPI
# contract. Frontend teams use this to generate typed API clients automatically.

from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from .models import Project, ProjectMembership


class ProjectSerializer(serializers.ModelSerializer):
    owner_email = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id", "name", "description", "status",
            "owner", "owner_email", "member_count",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "owner", "owner_email", "member_count", "created_at", "updated_at"]

    @extend_schema_field(serializers.EmailField())
    def get_owner_email(self, obj) -> str:
        return obj.owner.email

    @extend_schema_field(serializers.IntegerField())
    def get_member_count(self, obj) -> int:
        return obj.members.count()


class ProjectCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ["name", "description", "status"]

    def create(self, validated_data):
        from django.db import transaction
        from apps.users.models import _audit_user

        with transaction.atomic():
            # INTERVIEW TALKING POINT: atomic() ensures both the Project row
            # and the owner ProjectMembership row are created together.
            # If the membership insert fails, the project row is rolled back.
            project = Project.objects.create(
                owner=self.context["request"].user,
                **validated_data,
            )
            ProjectMembership.objects.create(
                project=project,
                user=self.context["request"].user,
                role="OWNER",
            )

            # Track metric
            from core.metrics import project_created_total
            project_created_total.labels(
                owner_role=self.context["request"].user.role
            ).inc()

        return project
