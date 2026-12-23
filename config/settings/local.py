"""Local development settings."""

from .base import *  # noqa: F403, F401
from .base import LOG_LEVEL, REST_FRAMEWORK, configure_structlog

DEBUG = True
ALLOWED_HOSTS = ["*"]

# Allow browsable API in local development
REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = (
    "rest_framework.renderers.JSONRenderer",
    "rest_framework.renderers.BrowsableAPIRenderer",
)

LOGGING = configure_structlog(log_level=LOG_LEVEL, log_format="console")
