# INTERVIEW TALKING POINT: IDOR test asserts 404 not 403 — returning 403
# confirms the object exists, leaking information to an attacker.
# Mass-assignment test verifies that even if the client POSTs sensitive
# fields, the serializer's allowlist silently ignores them.

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.users.models import CustomUser
from apps.projects.models import Project


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def user_a(db):
    return CustomUser.objects.create_user(email="alice@example.com", password="pw123456")


@pytest.fixture
def user_b(db):
    return CustomUser.objects.create_user(email="bob@example.com", password="pw123456")


@pytest.fixture
def client_a(user_a):
    c = APIClient()
    c.force_authenticate(user=user_a)
    return c


@pytest.fixture
def client_b(user_b):
    c = APIClient()
    c.force_authenticate(user=user_b)
    return c


@pytest.fixture
def project_b(user_b):
    return Project.objects.create(owner=user_b, name="Bob's Secret Project")


# ── IDOR tests ────────────────────────────────────────────────────────────────

class TestIDOR:
    def test_cannot_read_another_users_project(self, client_a, project_b):
        """
        User A requests User B's project.
        Must return 404 — not 403 — because 403 leaks the object's existence.
        The queryset filter makes the object simply not found.
        """
        url = reverse("project-detail", kwargs={"pk": str(project_b.pk)})
        resp = client_a.get(url)
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_cannot_patch_another_users_project(self, client_a, project_b):
        url = reverse("project-detail", kwargs={"pk": str(project_b.pk)})
        resp = client_a.patch(url, {"name": "Hacked"}, format="json")
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        project_b.refresh_from_db()
        assert project_b.name == "Bob's Secret Project"

    def test_cannot_delete_another_users_project(self, client_a, project_b):
        url = reverse("project-detail", kwargs={"pk": str(project_b.pk)})
        resp = client_a.delete(url)
        assert resp.status_code == status.HTTP_404_NOT_FOUND
        assert Project.objects.filter(pk=project_b.pk).exists()


# ── Mass-assignment tests ─────────────────────────────────────────────────────

class TestMassAssignment:
    def test_cannot_escalate_own_role(self, client_a, user_a):
        original_role = user_a.role
        resp = client_a.patch(
            reverse("user-me"),
            {"role": "ADMIN", "is_staff": True, "is_superuser": True},
            format="json",
        )
        # 200 OK — update succeeds but sensitive fields are ignored
        assert resp.status_code == status.HTTP_200_OK
        user_a.refresh_from_db()
        assert user_a.role == original_role
        assert user_a.is_staff is False
        assert user_a.is_superuser is False

    def test_cannot_change_own_id(self, client_a, user_a):
        import uuid
        fake_id = str(uuid.uuid4())
        resp = client_a.patch(
            reverse("user-me"),
            {"id": fake_id},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        user_a.refresh_from_db()
        assert str(user_a.id) != fake_id


# ── Token rotation tests ──────────────────────────────────────────────────────

class TestTokenRotation:
    def test_used_refresh_token_is_rejected(self, db):
        """
        After rotation, replaying the old refresh token must return 401.
        This closes the window for refresh token theft — even a stolen token
        is invalidated the moment the legitimate client rotates it.
        """
        CustomUser.objects.create_user(email="carol@example.com", password="pw123456")

        client = APIClient()
        # Step 1: login
        resp = client.post(
            "/api/v1/token/login/",
            {"email": "carol@example.com", "password": "pw123456"},
            format="json",
        )
        assert resp.status_code == 200
        first_cookie = resp.cookies.get("refresh_token")
        assert first_cookie is not None, "Refresh cookie not set"

        # Step 2: rotate
        client.cookies["refresh_token"] = first_cookie.value
        resp2 = client.post("/api/v1/token/refresh/")
        assert resp2.status_code == 200

        # Step 3: replay old token — must be rejected
        client.cookies["refresh_token"] = first_cookie.value
        resp3 = client.post("/api/v1/token/refresh/")
        assert resp3.status_code == 401
