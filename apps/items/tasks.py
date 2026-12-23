"""Celery background tasks and periodic scheduled jobs for Items."""

from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from core.logging import get_logger

logger = get_logger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def process_item_created(self, item_id: str) -> dict[str, str]:
    """Example asynchronous background job triggered after item creation."""
    from apps.items.models import Item

    item = Item.objects.filter(pk=item_id).first()
    if not item:
        logger.warning("process_item_created_missing", item_id=item_id)
        return {"status": "not_found", "item_id": item_id}

    logger.info("process_item_created_completed", item_id=item_id, sku=item.sku)
    return {"status": "processed", "item_id": item_id, "sku": item.sku}


@shared_task
def cleanup_archived_items(days_old: int = 30) -> dict[str, int]:
    """Periodic scheduled job to permanently purge old soft-deleted items."""
    from apps.items.models import Item

    cutoff = timezone.now() - timedelta(days=days_old)
    deleted_count, _ = Item.all_objects.filter(deleted_at__lt=cutoff).delete()
    logger.info("cleanup_archived_items_completed", deleted_count=deleted_count, days_old=days_old)
    return {"deleted_count": deleted_count}


@shared_task
def emit_inventory_heartbeat() -> dict[str, int]:
    """Periodic scheduled job logging active item inventory counts."""
    from apps.items.models import Item

    total_active = Item.objects.count()
    logger.info("inventory_heartbeat", total_active_items=total_active)
    return {"total_active_items": total_active}
