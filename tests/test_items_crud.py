"""Tests for Items CRUD, filtering, duplicate SKU validation, object RBAC, and tasks."""

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.utils import timezone

from apps.items.models import Item
from apps.items.tasks import cleanup_archived_items, process_item_created


@pytest.mark.django_db
def test_item_crud_lifecycle(auth_client, user):
    # Create
    create_res = auth_client.post(
        "/api/v1/items/",
        {
            "sku": "item-001",
            "name": "Mechanical Keyboard",
            "description": "Tactile switches",
            "price": "149.99",
            "quantity": 10,
        },
        format="json",
    )
    assert create_res.status_code == 201
    item_id = create_res.json()["data"]["id"]
    assert create_res.json()["data"]["sku"] == "ITEM-001"

    # Duplicate SKU rejected
    dup_res = auth_client.post(
        "/api/v1/items/",
        {"sku": "item-001", "name": "Duplicate SKU", "price": "10.00"},
        format="json",
    )
    assert dup_res.status_code == 400
    assert dup_res.json()["error"]["code"] == "validation_error"

    # List with search & price range filters
    list_res = auth_client.get("/api/v1/items/?search=Keyboard&min_price=100&max_price=200")
    assert list_res.status_code == 200
    list_body = list_res.json()
    assert list_body["success"] is True
    assert list_body["meta"]["pagination"]["count"] == 1

    # Retrieve (cached)
    get_res = auth_client.get(f"/api/v1/items/{item_id}/")
    assert get_res.status_code == 200
    assert get_res.json()["data"]["name"] == "Mechanical Keyboard"

    # Update (same SKU allowed for same instance)
    patch_res = auth_client.patch(
        f"/api/v1/items/{item_id}/",
        {"sku": "item-001", "price": "129.99"},
        format="json",
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["data"]["price"] == "129.99"

    # Soft delete
    del_res = auth_client.delete(f"/api/v1/items/{item_id}/")
    assert del_res.status_code == 200
    assert Item.objects.filter(pk=item_id).count() == 0
    assert Item.all_objects.filter(pk=item_id).count() == 1


@pytest.mark.django_db
def test_non_owner_cannot_modify_item(auth_client, other_auth_client, admin_client):
    create_res = auth_client.post(
        "/api/v1/items/",
        {"sku": "OWN-1", "name": "Owner Item", "price": "10.00"},
        format="json",
    )
    item_id = create_res.json()["data"]["id"]

    # Another regular user cannot update
    forbidden = other_auth_client.patch(
        f"/api/v1/items/{item_id}/",
        {"name": "Hijacked"},
        format="json",
    )
    assert forbidden.status_code == 403

    # Admin can update
    allowed = admin_client.patch(
        f"/api/v1/items/{item_id}/",
        {"name": "Admin Updated"},
        format="json",
    )
    assert allowed.status_code == 200
    assert allowed.json()["data"]["name"] == "Admin Updated"


@pytest.mark.django_db
def test_external_import_idempotent_and_task_edge_cases(auth_client, user):
    mock_post = {"id": 99, "title": "Imported Widget", "body": "Details"}
    with patch(
        "core.integrations.jsonplaceholder.ExternalCatalogClient.fetch_post",
        return_value=mock_post,
    ):
        first = auth_client.post("/api/v1/items/import-external/", {"external_id": 99}, format="json")
        second = auth_client.post("/api/v1/items/import-external/", {"external_id": 99}, format="json")

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["data"]["id"] == second.json()["data"]["id"]

    # Missing item ID in background task
    missing_result = process_item_created("00000000-0000-0000-0000-000000000000")
    assert missing_result["status"] == "not_found"

    # Cleanup task permanently removes old soft-deleted items
    old_item = Item.objects.create(sku="OLD-DEL", name="Old Deleted", owner=user)
    Item.all_objects.filter(pk=old_item.pk).update(deleted_at=timezone.now() - timedelta(days=45))
    cleanup = cleanup_archived_items(days_old=30)
    assert cleanup["deleted_count"] == 1
