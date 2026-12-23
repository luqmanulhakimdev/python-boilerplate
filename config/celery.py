import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

app = Celery("django_boilerplate")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# Periodic scheduled jobs (can also be managed dynamically via django-celery-beat in DB)
app.conf.beat_schedule = {
    "cleanup-stale-soft-deleted-items-daily": {
        "task": "apps.items.tasks.cleanup_archived_items",
        "schedule": crontab(hour=2, minute=0),
        "kwargs": {"days_old": 30},
    },
    "heartbeat-metrics-every-5-minutes": {
        "task": "apps.items.tasks.emit_inventory_heartbeat",
        "schedule": crontab(minute="*/5"),
    },
}
