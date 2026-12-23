"""Unit tests for KafkaService (mocked broker), consume_kafka command, and RedisService edge cases."""

from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.management import call_command

from core.logging import get_correlation_id
from core.management.commands.consume_kafka import handle_event
from core.services.kafka_service import KafkaService
from core.services.redis_service import RedisService


def test_kafka_service_publish_flush_and_health_when_enabled(settings):
    settings.KAFKA_ENABLED = True
    service = KafkaService()
    mock_producer = MagicMock()
    service._producer = mock_producer

    # Publish success
    ok = service.publish(event_type="item.created", payload={"id": "1"}, key="1")
    assert ok is True
    mock_producer.produce.assert_called_once()
    mock_producer.poll.assert_called_once_with(0)

    # Flush
    service.flush(timeout=2.0)
    mock_producer.flush.assert_called_once_with(2.0)

    # Health check ok
    mock_producer.list_topics.return_value = {"topics": []}
    assert service.health_check() is True

    # Health check failure
    mock_producer.list_topics.side_effect = RuntimeError("broker down")
    assert service.health_check() is False

    # Publish failure handled gracefully
    mock_producer.produce.side_effect = RuntimeError("produce failed")
    assert service.publish(event_type="item.created", payload={"id": "2"}) is False

    # Delivery report callbacks (error and success paths)
    KafkaService._delivery_report("timeout", MagicMock())
    mock_msg = MagicMock()
    mock_msg.topic.return_value = "app.events"
    mock_msg.partition.return_value = 0
    mock_msg.offset.return_value = 10
    KafkaService._delivery_report(None, mock_msg)


def test_consume_kafka_handler_and_management_command():
    handle_event(
        {
            "event_id": "evt-1",
            "event_type": "item.created",
            "correlation_id": "corr-kafka-99",
            "payload": {"sku": "ABC-1"},
        }
    )
    assert get_correlation_id() == "corr-kafka-99"

    out = StringIO()
    with patch("core.management.commands.consume_kafka.kafka_service.consume") as mock_consume:
        call_command("consume_kafka", "--topics", "app.events", stdout=out)
        mock_consume.assert_called_once()
    assert "Starting Kafka consumer" in out.getvalue()


def test_redis_service_get_or_set_and_error_resilience():
    svc = RedisService(default_ttl=60)

    # get_or_set computes once and caches
    calls = {"n": 0}

    def loader():
        calls["n"] += 1
        return {"computed": True}

    assert svc.get_or_set("key:computed", loader) == {"computed": True}
    assert svc.get_or_set("key:computed", loader) == {"computed": True}
    assert calls["n"] == 1

    # Graceful fallback on cache backend errors
    with patch("core.services.redis_service.cache") as mock_cache:
        mock_cache.get.side_effect = RuntimeError("redis down")
        mock_cache.set.side_effect = RuntimeError("redis down")
        mock_cache.delete.side_effect = RuntimeError("redis down")

        assert svc.get("k", default="fallback") == "fallback"
        assert svc.set("k", "v") is False
        assert svc.delete("k") is False
        assert svc.health_check() is False
