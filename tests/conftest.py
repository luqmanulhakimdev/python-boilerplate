"""Shared pytest fixtures for API tests."""

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import UserRole

User = get_user_model()


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="user@example.com",
        password="StrongPassword123!",
        full_name="Regular User",
        role=UserRole.USER,
    )


@pytest.fixture
def other_user(db):
    return User.objects.create_user(
        email="other@example.com",
        password="StrongPassword123!",
        full_name="Other User",
        role=UserRole.USER,
    )


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser(
        email="admin@example.com",
        password="AdminPassword123!",
        full_name="Admin User",
    )


def _auth_client_for(account) -> APIClient:
    client = APIClient()
    refresh = RefreshToken.for_user(account)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
    return client


@pytest.fixture
def auth_client(user) -> APIClient:
    return _auth_client_for(user)


@pytest.fixture
def other_auth_client(other_user) -> APIClient:
    return _auth_client_for(other_user)


@pytest.fixture
def admin_client(admin_user) -> APIClient:
    return _auth_client_for(admin_user)
