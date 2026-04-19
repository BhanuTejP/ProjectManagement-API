# INTERVIEW TALKING POINT: UUID PKs prevent enumeration attacks; soft-delete
# preserves audit trails; AuditLog via signals decouples audit from business logic.

from __future__ import annotations
import uuid
from contextvars import ContextVar

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.db import models
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.utils import timezone


# Thread-safe context var to carry request.user into signal receivers
_audit_user: ContextVar = ContextVar("_audit_user", default=None)


class CustomUserManager(BaseUserManager):
    def create_user(self, email: str, password: str | None = None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra_fields)


class CustomUser(AbstractBaseUser, PermissionsMixin):
    ROLE_CHOICES = [
        ("ADMIN", "Admin"),
        ("MEMBER", "Member"),
        ("VIEWER", "Viewer"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="MEMBER")
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = CustomUserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "users"

    def __str__(self):
        return self.email


# ── Soft-delete infrastructure ────────────────────────────────────────────────

class SoftDeleteManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class SoftDeleteMixin(models.Model):
    """
    INTERVIEW TALKING POINT: Never hard-delete in enterprise. Audit trails,
    GDPR anonymisation (mark + scrub PII, not DROP), and compliance all
    require rows to persist. Soft-delete is the enterprise default.
    """
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = SoftDeleteManager()
    all_objects = models.Manager()

    def delete(self, using=None, keep_parents=False):
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.save(update_fields=["is_deleted", "deleted_at"])

    def hard_delete(self):
        super().delete()

    class Meta:
        abstract = True


# ── AuditLog ──────────────────────────────────────────────────────────────────

class AuditLog(models.Model):
    ACTION_CHOICES = [("CREATE", "Create"), ("UPDATE", "Update"), ("DELETE", "Delete")]

    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, related_name="audit_logs"
    )
    action = models.CharField(max_length=10, choices=ACTION_CHOICES)
    model_name = models.CharField(max_length=100)
    object_id = models.CharField(max_length=255)
    diff_json = models.JSONField(default=dict)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "audit_logs"
        ordering = ["-timestamp"]
        default_permissions = ("view",)

    def __str__(self):
        return f"{self.action} {self.model_name}:{self.object_id}"


# ── Signal receivers ──────────────────────────────────────────────────────────

_SKIP_APPS = frozenset(["auth", "contenttypes", "sessions", "token_blacklist", "admin", "migrations"])
_SKIP_MODELS = frozenset(["AuditLog", "LogEntry"])


def _serialize(instance) -> dict:
    from django.forms.models import model_to_dict
    try:
        return {k: str(v) for k, v in model_to_dict(instance).items()}
    except Exception:
        return {}


@receiver(post_save)
def audit_on_save(sender, instance, created, **kwargs):
    if sender.__name__ in _SKIP_MODELS:
        return
    if not hasattr(instance, "_meta"):
        return
    if sender._meta.app_label in _SKIP_APPS:
        return

    try:
        AuditLog.objects.create(
            user=_audit_user.get(),
            action="CREATE" if created else "UPDATE",
            model_name=sender.__name__,
            object_id=str(instance.pk),
            diff_json=_serialize(instance),
        )
    except Exception:
        pass


@receiver(post_delete)
def audit_on_delete(sender, instance, **kwargs):
    if sender.__name__ in _SKIP_MODELS:
        return
    if not hasattr(instance, "_meta"):
        return
    if sender._meta.app_label in _SKIP_APPS:
        return

    try:
        AuditLog.objects.create(
            user=_audit_user.get(),
            action="DELETE",
            model_name=sender.__name__,
            object_id=str(instance.pk),
            diff_json={},
        )
    except Exception:
        pass
