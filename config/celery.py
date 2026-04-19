# INTERVIEW TALKING POINT: Celery beat scheduler runs in a single dedicated
# container — multiple beat instances cause duplicate task executions.

import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("pm")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "generate-weekly-report": {
        "task": "celery_tasks.reports.generate_weekly_report",
        "schedule": crontab(hour=8, minute=0, day_of_week="monday"),
    },
}
app.conf.timezone = "UTC"
