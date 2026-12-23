"""Unit tests for User, UserManager, BaseModel soft-delete, and Item model behavior."""

import pytest
from django.contrib.auth import get_user_model

from apps.accounts.models import UserRole
from apps.items.models import Item

User = get_user_model()


@pytest.mark.django_db
def test_user_manager_validations_and_roles():
    with pytest.raises(ValueError, match="email"):
        User.objects.create_user(email="", password="Password123!")

    with pytest.raises(ValueError, match="is_staff=True"):
        User.objects.create_superuser(email="a@example.com", password="Password123!", is_staff=False)

    with pytest.raises(ValueError, match="is_superuser=True"):
        User.objects.create_superuser(email="b@example.com", password="Password123!", is_superuser=False)

    manager = User.objects.create_user(
        email="MANAGER@Example.com",
        password="Password123!",
        role=UserRole.MANAGER,
    )
    assert str(manager) == "manager@example.com"
    assert manager.is_manager is True
    assert manager.is_admin is False


@pytest.mark.django_db
def test_base_model_soft_delete_and_restore(user):
    item = Item.objects.create(sku="SOFT-1", name="Soft Delete Test", owner=user)
    assert str(item) == "SOFT-1 - Soft Delete Test"
    assert item.is_deleted is False

    # Instance soft_delete & restore
    item.soft_delete()
    assert item.is_deleted is True
    assert Item.objects.filter(pk=item.pk).count() == 0
    assert Item.all_objects.deleted().filter(pk=item.pk).count() == 1

    item.restore()
    assert item.is_deleted is False
    assert Item.objects.filter(pk=item.pk).count() == 1

    # QuerySet bulk soft_delete
    updated = Item.objects.filter(pk=item.pk).soft_delete()
    assert updated == 1
    assert Item.objects.filter(pk=item.pk).count() == 0
