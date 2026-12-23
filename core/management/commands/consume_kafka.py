"""Django management command to run the Kafka event consumer worker."""

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand

from core.logging import get_logger, set_correlation_id
from core.services.kafka_service import kafka_service

logger = get_logger(__name__)


def handle_event(event: dict[str, Any]) -> None:
    """Route incoming Kafka events by event_type."""
    correlation_id = event.get("correlation_id", "")
    if correlation_id:
        set_correlation_id(correlation_id)

    event_type = event.get("event_type", "unknown")
    logger.info(
        "kafka_event_received",
        event_id=event.get("event_id"),
        event_type=event_type,
        payload=event.get("payload"),
    )


class Command(BaseCommand):
    help = "Start a Kafka consumer listening to application domain events."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--topics",
            nargs="+",
            default=[settings.KAFKA_DEFAULT_TOPIC],
            help="Kafka topics to subscribe to.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        topics: list[str] = options["topics"]
        self.stdout.write(self.style.SUCCESS(f"Starting Kafka consumer on topics: {topics}"))
        kafka_service.consume(topics=topics, handler=handle_event)
