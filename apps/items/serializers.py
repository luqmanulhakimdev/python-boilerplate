"""Serializers for Item CRUD operations."""

from rest_framework import serializers

from apps.items.models import Item


class ItemSerializer(serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True)

    class Meta:
        model = Item
        fields = (
            "id",
            "sku",
            "name",
            "description",
            "price",
            "quantity",
            "status",
            "metadata",
            "owner",
            "owner_email",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "owner", "owner_email", "created_at", "updated_at")


class ItemCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Item
        fields = ("sku", "name", "description", "price", "quantity", "status", "metadata")

    def validate_sku(self, value: str) -> str:
        normalized = value.strip().upper()
        qs = Item.all_objects.filter(sku=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("An item with this SKU already exists.")
        return normalized
