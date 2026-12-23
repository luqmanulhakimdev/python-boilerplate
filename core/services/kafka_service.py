"""Kafka producer & consumer service using confluent-kafka with structured envelopes."""

import json
import uuid
from collections.abc import Callable
from typing import Any

from django.conf import settings

from core.helpers import utc_now_iso
from core.logging import get_correlation_id, get_logger
from core.metrics import KAFKA_MESSAGES_PUBLISHED_TOTAL

logger = get_logger(__name__)


class KafkaService:
    """Lazy-initialized Kafka producer/consumer with graceful degradation when disabled."""

    def __init__(self) -> None:
        self._producer: Any = None

    @property
    def enabled(self) -> bool:
        return bool(getattr(settings, "KAFKA_ENABLED", False))

    def _get_producer(self) -> Any:
        if self._producer is None:
            from confluent_kafka import Producer

            self._producer = Producer(
                {
                    "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
                    "client.id": settings.KAFKA_CLIENT_ID,
                    "acks": "all",
                    "enable.idempotence": True,
                    "retries": 3,
                }
            )
        return self._producer

    def publish(
        self,
        *,
        event_type: str,
        payload: dict[str, Any],
        topic: str | None = None,
        key: str | None = None,
    ) -> bool:
        """Publish a domain event envelope with correlation ID headers."""
        target_topic = topic or settings.KAFKA_DEFAULT_TOPIC
        correlation_id = get_correlation_id() or str(uuid.uuid4())
        event_id = str(uuid.uuid4())

        envelope = {
            "event_id": event_id,
            "event_type": event_type,
            "timestamp": utc_now_iso(),
            "correlation_id": correlation_id,
            "source": settings.APP_NAME,
            "payload": payload,
        }

        if not self.enabled:
            logger.debug(
                "kafka_publish_skipped_disabled",
                topic=target_topic,
                event_type=event_type,
                event_id=event_id,
            )
            return False

        try:
            producer = self._get_producer()
            producer.produce(
                topic=target_topic,
                key=(key or event_id).encode("utf-8"),
                value=json.dumps(envelope, default=str).encode("utf-8"),
                headers=[
                    ("x-correlation-id", correlation_id.encode("utf-8")),
                    ("x-event-type", event_type.encode("utf-8")),
                ],
                callback=self._delivery_report,
            )
            producer.poll(0)
            KAFKA_MESSAGES_PUBLISHED_TOTAL.labels(topic=target_topic, status="success").inc()
            logger.info(
                "kafka_event_published",
                topic=target_topic,
                event_type=event_type,
                event_id=event_id,
            )
            return True
        except Exception:
            KAFKA_MESSAGES_PUBLISHED_TOTAL.labels(topic=target_topic, status="error").inc()
            logger.exception(
                "kafka_publish_failed",
                topic=target_topic,
                event_type=event_type,
            )
            return False

    def flush(self, timeout: float = 5.0) -> None:
        if self._producer is not None:
            self._producer.flush(timeout)

    def consume(
        self,
        topics: list[str],
        handler: Callable[[dict[str, Any]], None],
        poll_timeout: float = 1.0,
    ) -> None:
        """Blocking consumer loop for processing Kafka events."""
        from confluent_kafka import Consumer, KafkaError

        consumer = Consumer(
            {
                "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
                "group.id": settings.KAFKA_CONSUMER_GROUP,
                "auto.offset.reset": "earliest",
                "enable.auto.commit": False,
            }
        )
        consumer.subscribe(topics)
        logger.info("kafka_consumer_started", topics=topics, group=settings.KAFKA_CONSUMER_GROUP)

        try:
            while True:
                msg = consumer.poll(timeout=poll_timeout)
                if msg is None:
                    continue
                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue
                    logger.error("kafka_consumer_error", error=str(msg.error()))
                    continue

                try:
                    event = json.loads(msg.value().decode("utf-8"))
                    handler(event)
                    consumer.commit(message=msg)
                except Exception:
                    logger.exception(
                        "kafka_message_processing_failed",
                        topic=msg.topic(),
                        partition=msg.partition(),
                        offset=msg.offset(),
                    )
        finally:
            consumer.close()
            logger.info("kafka_consumer_stopped")

    def health_check(self) -> bool:
        if not self.enabled:
            return True
        try:
            producer = self._get_producer()
            metadata = producer.list_topics(timeout=2.0)
            return metadata is not None
        except Exception:
            logger.warning("kafka_health_check_failed", exc_info=True)
            return False

    @staticmethod
    def _delivery_report(err: Any, msg: Any) -> None:
        if err is not None:
            logger.error("kafka_delivery_failed", error=str(err))
        else:
            logger.debug(
                "kafka_delivery_confirmed",
                topic=msg.topic(),
                partition=msg.partition(),
                offset=msg.offset(),
            )


kafka_service = KafkaService()
