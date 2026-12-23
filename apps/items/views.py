"""REST API ViewSet for Item CRUD and external API import."""

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.permissions import IsOwnerOrAdmin
from apps.items.filters import ItemFilter
from apps.items.models import Item
from apps.items.serializers import ItemCreateUpdateSerializer, ItemSerializer
from apps.items.services import ItemService
from core.responses import api_response


class ItemViewSet(viewsets.ModelViewSet):
    """CRUD API for Items with filtering, search, Redis caching, Kafka events, and RBAC."""

    queryset = Item.objects.select_related("owner").all()
    permission_classes = [IsAuthenticated, IsOwnerOrAdmin]
    filterset_class = ItemFilter
    search_fields = ["sku", "name", "description"]
    ordering_fields = ["created_at", "updated_at", "price", "name"]
    ordering = ["-created_at"]

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return ItemCreateUpdateSerializer
        return ItemSerializer

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        item = self.get_object()
        data = ItemService.get_cached_item(item)
        return api_response(data=data)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = ItemService.create_item(
            owner=request.user,
            validated_data=serializer.validated_data,
        )
        return api_response(
            data=ItemSerializer(item).data,
            message="Item created successfully.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request: Request, *args, **kwargs) -> Response:
        partial = kwargs.pop("partial", False)
        item = self.get_object()
        serializer = self.get_serializer(item, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated = ItemService.update_item(
            item=item,
            validated_data=serializer.validated_data,
        )
        return api_response(
            data=ItemSerializer(updated).data,
            message="Item updated successfully.",
        )

    def destroy(self, request: Request, *args, **kwargs) -> Response:
        item = self.get_object()
        ItemService.delete_item(item=item)
        return api_response(
            message="Item deleted successfully.",
            status_code=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["post"], url_path="import-external")
    def import_external(self, request: Request) -> Response:
        """Import an item from the configured external API."""
        post_id = int(request.data.get("external_id", 1))
        item = ItemService.import_from_external_api(
            owner=request.user,
            external_post_id=post_id,
        )
        return api_response(
            data=ItemSerializer(item).data,
            message="External item imported successfully.",
            status_code=status.HTTP_201_CREATED,
        )
