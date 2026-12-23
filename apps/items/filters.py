"""Django-filter FilterSet for Item queries."""

import django_filters

from apps.items.models import Item


class ItemFilter(django_filters.FilterSet):
    min_price = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="price", lookup_expr="lte")

    class Meta:
        model = Item
        fields = ["status", "sku", "owner", "min_price", "max_price"]
