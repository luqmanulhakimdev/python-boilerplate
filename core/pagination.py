"""Standardized pagination classes for DRF."""

from typing import Any

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from core.logging import get_correlation_id, get_request_id


class StandardPageNumberPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data: Any) -> Response:
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": data,
                "meta": {
                    "correlation_id": get_correlation_id(),
                    "request_id": get_request_id(),
                    "pagination": {
                        "count": self.page.paginator.count,
                        "total_pages": self.page.paginator.num_pages,
                        "current_page": self.page.number,
                        "page_size": self.get_page_size(self.request),
                        "next": self.get_next_link(),
                        "previous": self.get_previous_link(),
                    },
                },
            }
        )
