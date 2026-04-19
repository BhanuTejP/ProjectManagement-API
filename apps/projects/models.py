# INTERVIEW TALKING POINT: Composite index on (owner, status) matches the
# dashboard query pattern exactly. select_for_update() in the task view
# serialises concurrent writes, preventing lost-update race conditions.

import uuid
from django.db import models
from django.conf import settings
from apps.users.models import SoftDeleteMixin


class Project(SoftDeleteMixin):
    STATUS_CHOICES = [
        ("ACTIVE", "Active"),
        ("ON_HOLD", "On Hold"),
        ("COMPLETED", "Completed"),
        ("ARCHIVED", "Archived"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owned_projects",
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through="ProjectMembership",
        related_name="member_projects",
        blank=True,
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="ACTIVE",
        db_index=True,  # individual index for status-only filters
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "projects"
        ordering = ["-created_at"]
        indexes = [
            # INTERVIEW TALKING POINT: Composite index serves the primary
            # dashboard query: WHERE owner_id = %s AND status = %s
            # without it, Postgres would do a full table scan on large datasets.
            models.Index(fields=["owner", "status"], name="idx_project_owner_status"),
        ]

    def __str__(self):
        return self.name


class ProjectMembership(models.Model):
    """Through model allows adding role metadata to the M2M relationship."""

    ROLE_CHOICES = [("OWNER", "Owner"), ("MEMBER", "Member"), ("VIEWER", "Viewer")]

    project = models.ForeignKey(Project, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="MEMBER")
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "project_memberships"
        unique_together = [("project", "user")]
