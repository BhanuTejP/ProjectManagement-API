# INTERVIEW TALKING POINT: This test proves select_for_update() works.
# Two threads hit PATCH /tasks/<id>/ simultaneously. Without the row lock
# both reads see status=TODO, both writes succeed — a lost update. With
# select_for_update(), the second thread blocks until the first commits,
# then sees the already-updated row and returns 409.

import threading
import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.users.models import CustomUser
from apps.projects.models import Project
from apps.tasks_app.models import Task


@pytest.fixture
def owner(db):
    return CustomUser.objects.create_user(email="owner@example.com", password="pw123456")


@pytest.fixture
def task(owner):
    project = Project.objects.create(owner=owner, name="Sprint 1")
    return Task.objects.create(title="Write tests", project=project, status="TODO")


@pytest.mark.django_db(transaction=True)
class TestRaceCondition:
    def test_concurrent_task_completion_is_consistent(self, owner, task):
        results: list[int] = []
        errors: list[str] = []

        def complete(user):
            client = APIClient()
            client.force_authenticate(user=user)
            try:
                url = reverse("task-detail", kwargs={"pk": str(task.pk)})
                r = client.patch(url, {"status": "DONE"}, format="json")
                results.append(r.status_code)
            except Exception as exc:
                errors.append(str(exc))

        # Two users try to mark the same task done simultaneously
        user2 = CustomUser.objects.create_user(email="member@example.com", password="pw123456")
        task.project.members.add(user2)

        t1 = threading.Thread(target=complete, args=(owner,))
        t2 = threading.Thread(target=complete, args=(user2,))
        t1.start(); t2.start()
        t1.join(); t2.join()

        assert not errors, f"Thread errors: {errors}"

        task.refresh_from_db()
        assert task.status == "DONE"  # final state is always consistent

        # Exactly one 200 and one 409 (conflict) — not two 200s
        assert sorted(results) == sorted([200, 409]), (
            f"Expected [200, 409], got {results}. "
            "select_for_update() may not be active."
        )
