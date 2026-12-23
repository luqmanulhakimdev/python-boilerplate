"""Tests for Redis service, Kafka service, Celery tasks, and External API integration."""

from unittest.mock import patch

import pytest

from apps.items.tasks import cleanup_archived_items, emit_inventory_heartbeat, process_item_created
from core.services.kafka_service import kafka_service
from core.services.redis_service import redis_service


def test_redis_service_operations():
    assert redis_service.set("test:key", {"hello": "world"}, ttl=60) is True
    assert redis_service.get("test:key") == {"hello": "world"}
    assert redis_service.increment("test:counter", 2) == 2
    assert redis_service.increment("test:counter", 3) == 5

    with redis_service.distributed_lock("my-job") as acquired:
        assert acquired is True
        with redis_service.distributed_lock("my-job") as second_attempt:
            assert second_attempt is False

    assert redis_service.delete("test:key") is True
    assert redis_service.get("test:key") is None


def test_kafka_service_graceful_when_disabled():
    # In test settings KAFKA_ENABLED=False, publish should safely no-op and return False
    published = kafka_service.publish(event_type="test.event", payload={"ok": True})
    assert published is False
    assert kafka_service.health_check() is True


@pytest.mark.django_db
def test_external_api_import_and_celery_tasks(auth_client):
    mock_post = {
        "id": 42,
        "title": "Sample External Product",
        "body": "Imported from upstream API",
    }
    with patch(
        "core.integrations.jsonplaceholder.ExternalCatalogClient.fetch_post",
        return_value=mock_post,
    ):
        response = auth_client.post(
            "/api/v1/items/import-external/",
            {"external_id": 42},
            format="json",
        )

    assert response.status_code == 201
    item_id = response.json()["data"]["id"]
    assert response.json()["data"]["name"] == "Sample External Product"

    # Run Celery tasks synchronously
    assert process_item_created(item_id)["status"] == "processed"
    assert emit_inventory_heartbeat()["total_active_items"] >= 1
    assert cleanup_archived_items(days_old=30)["deleted_count"] == 0
