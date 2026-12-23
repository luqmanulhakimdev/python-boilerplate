"""Example third-party API client demonstrating BaseAPIClient usage."""

from typing import Any

from django.conf import settings

from core.integrations.base_client import BaseAPIClient


class ExternalCatalogClient(BaseAPIClient):
    """Sample integration client fetching external catalog/post resources."""

    def __init__(self) -> None:
        super().__init__(
            service_name="external-catalog",
            base_url=settings.EXTERNAL_API_BASE_URL,
            timeout=settings.EXTERNAL_API_TIMEOUT_SECONDS,
            max_retries=settings.EXTERNAL_API_MAX_RETRIES,
        )

    def fetch_post(self, post_id: int) -> dict[str, Any]:
        return self.get(f"/posts/{post_id}")

    def list_posts(self, limit: int = 5) -> list[dict[str, Any]]:
        return self.get("/posts", params={"_limit": limit})
