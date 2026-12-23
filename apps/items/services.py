"""Service layer encapsulating Item business logic, Redis caching, Kafka events, and async jobs."""

from typing import Any

from django.db import transaction

from apps.items.models import Item
from apps.items.serializers import ItemSerializer
from apps.items.tasks import process_item_created
from core.helpers import sanitize_slug
from core.integrations.jsonplaceholder import ExternalCatalogClient
from core.logging import get_logger
from core.services.kafka_service import kafka_service
from core.services.redis_service import redis_service

logger = get_logger(__name__)


class ItemService:
    """Clean service layer keeping views thin and side effects cohesive."""

    CACHE_PREFIX = "items:detail"

    @classmethod
    def _cache_key(cls, item_id: Any) -> str:
        return f"{cls.CACHE_PREFIX}:{item_id}"

    @classmethod
    def get_cached_item(cls, item: Item) -> dict[str, Any]:
        key = cls._cache_key(item.id)
        return redis_service.get_or_set(
            key,
            loader=lambda: ItemSerializer(item).data,
            ttl=300,
        )

    @classmethod
    @transaction.atomic
    def create_item(cls, *, owner: Any, validated_data: dict[str, Any]) -> Item:
        item = Item.objects.create(owner=owner, **validated_data)

        # Publish Kafka event & enqueue async Celery job after DB transaction commits
        def _after_commit() -> None:
            serialized = ItemSerializer(item).data
            redis_service.set(cls._cache_key(item.id), serialized, ttl=300)
            kafka_service.publish(
                event_type="item.created",
                payload={"item_id": str(item.id), "sku": item.sku, "owner_id": str(owner.id)},
                key=str(item.id),
            )
            process_item_created.delay(str(item.id))

        transaction.on_commit(_after_commit)
        logger.info("item_created", item_id=str(item.id), sku=item.sku)
        return item

    @classmethod
    @transaction.atomic
    def update_item(cls, *, item: Item, validated_data: dict[str, Any]) -> Item:
        for attr, value in validated_data.items():
            setattr(item, attr, value)
        item.save()

        def _after_commit() -> None:
            redis_service.delete(cls._cache_key(item.id))
            kafka_service.publish(
                event_type="item.updated",
                payload={"item_id": str(item.id), "sku": item.sku},
                key=str(item.id),
            )

        transaction.on_commit(_after_commit)
        logger.info("item_updated", item_id=str(item.id), sku=item.sku)
        return item

    @classmethod
    @transaction.atomic
    def delete_item(cls, *, item: Item) -> None:
        item.soft_delete()

        def _after_commit() -> None:
            redis_service.delete(cls._cache_key(item.id))
            kafka_service.publish(
                event_type="item.deleted",
                payload={"item_id": str(item.id), "sku": item.sku},
                key=str(item.id),
            )

        transaction.on_commit(_after_commit)
        logger.info("item_soft_deleted", item_id=str(item.id), sku=item.sku)

    @classmethod
    def import_from_external_api(cls, *, owner: Any, external_post_id: int) -> Item:
        """Example workflow combining an outbound API client with local persistence."""
        client = ExternalCatalogClient()
        external_data = client.fetch_post(external_post_id)

        title = str(external_data.get("title", f"External Item {external_post_id}"))[:200]
        sku = f"EXT-{external_post_id}-{sanitize_slug(title, max_length=16).upper()}"

        existing = Item.objects.filter(sku=sku).first()
        if existing:
            return existing

        return cls.create_item(
            owner=owner,
            validated_data={
                "sku": sku,
                "name": title,
                "description": str(external_data.get("body", "")),
                "metadata": {"external_source": "jsonplaceholder", "external_id": external_post_id},
            },
        )
