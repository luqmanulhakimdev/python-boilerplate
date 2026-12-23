"""Structured logging configuration with correlation ID context propagation."""

from contextvars import ContextVar
from typing import Any

import structlog

_correlation_id_ctx: ContextVar[str] = ContextVar("correlation_id", default="")
_request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")


def set_correlation_id(value: str) -> None:
    _correlation_id_ctx.set(value)


def get_correlation_id() -> str:
    return _correlation_id_ctx.get()


def set_request_id(value: str) -> None:
    _request_id_ctx.set(value)


def get_request_id() -> str:
    return _request_id_ctx.get()


def add_correlation_context(
    _logger: Any, _method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """Structlog processor that injects correlation_id and request_id into every log."""
    correlation_id = get_correlation_id()
    request_id = get_request_id()
    if correlation_id:
        event_dict.setdefault("correlation_id", correlation_id)
    if request_id:
        event_dict.setdefault("request_id", request_id)
    return event_dict


def configure_structlog(log_level: str = "INFO", log_format: str = "json") -> dict[str, Any]:
    """Configure structlog and return a standard Django LOGGING dict."""
    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        add_correlation_context,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    renderer = (
        structlog.dev.ConsoleRenderer(colors=True)
        if log_format == "console"
        else structlog.processors.JSONRenderer()
    )

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "structured": {
                "()": structlog.stdlib.ProcessorFormatter,
                "foreign_pre_chain": shared_processors,
                "processors": [
                    structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                    renderer,
                ],
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "structured",
            },
        },
        "root": {
            "handlers": ["console"],
            "level": log_level,
        },
        "loggers": {
            "django": {"handlers": ["console"], "level": log_level, "propagate": False},
            "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
            "celery": {"handlers": ["console"], "level": log_level, "propagate": False},
            "apps": {"handlers": ["console"], "level": log_level, "propagate": False},
            "core": {"handlers": ["console"], "level": log_level, "propagate": False},
        },
    }


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)
