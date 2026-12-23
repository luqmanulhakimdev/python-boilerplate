from django.contrib import admin

from apps.items.models import Item


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "price", "quantity", "status", "owner", "created_at", "deleted_at")
    list_filter = ("status", "created_at")
    search_fields = ("sku", "name", "owner__email")
    readonly_fields = ("id", "created_at", "updated_at")
