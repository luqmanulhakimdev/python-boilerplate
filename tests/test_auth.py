"""Tests for authentication, JWT flows, profile management, password changes, and RBAC."""

import pytest
from rest_framework.test import APIRequestFactory

from apps.accounts.permissions import IsManagerOrAdmin


@pytest.mark.django_db
def test_register_login_refresh_and_logout_flow(api_client):
    reg_res = api_client.post(
        "/api/v1/auth/register/",
        {
            "email": "newuser@example.com",
            "full_name": "New User",
            "password": "ComplexPassword123!",
        },
        format="json",
    )
    assert reg_res.status_code == 201
    reg_body = reg_res.json()
    assert reg_body["success"] is True
    assert "access" in reg_body["data"]["tokens"]

    login_res = api_client.post(
        "/api/v1/auth/login/",
        {"email": "newuser@example.com", "password": "ComplexPassword123!"},
        format="json",
    )
    assert login_res.status_code == 200
    tokens = login_res.json()
    assert "access" in tokens
    assert "refresh" in tokens

    # Refresh token
    refresh_res = api_client.post(
        "/api/v1/auth/refresh/",
        {"refresh": tokens["refresh"]},
        format="json",
    )
    assert refresh_res.status_code == 200
    new_refresh = refresh_res.json()["refresh"]
    new_access = refresh_res.json()["access"]

    # Logout with missing refresh token -> 400
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {new_access}")
    missing_res = api_client.post("/api/v1/auth/logout/", {}, format="json")
    assert missing_res.status_code == 400
    assert missing_res.json()["error"]["code"] == "missing_refresh_token"

    # Logout with invalid refresh token -> 400
    invalid_res = api_client.post("/api/v1/auth/logout/", {"refresh": "not-a-jwt"}, format="json")
    assert invalid_res.status_code == 400
    assert invalid_res.json()["error"]["code"] == "invalid_token"

    # Logout with valid refresh token -> 200
    logout_res = api_client.post("/api/v1/auth/logout/", {"refresh": new_refresh}, format="json")
    assert logout_res.status_code == 200
    assert logout_res.json()["success"] is True


@pytest.mark.django_db
def test_me_endpoint_get_and_patch(api_client, auth_client, user):
    unauth_res = api_client.get("/api/v1/auth/me/")
    assert unauth_res.status_code == 401
    assert unauth_res.json()["success"] is False

    auth_res = auth_client.get("/api/v1/auth/me/")
    assert auth_res.status_code == 200
    assert auth_res.json()["data"]["email"] == user.email

    patch_res = auth_client.patch(
        "/api/v1/auth/me/",
        {"full_name": "Updated Name"},
        format="json",
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["data"]["full_name"] == "Updated Name"


@pytest.mark.django_db
def test_change_password_success_and_wrong_current(auth_client, user):
    wrong_res = auth_client.post(
        "/api/v1/auth/change-password/",
        {"current_password": "WrongPassword!", "new_password": "BrandNewPassword123!"},
        format="json",
    )
    assert wrong_res.status_code == 400
    assert wrong_res.json()["error"]["code"] == "validation_error"

    ok_res = auth_client.post(
        "/api/v1/auth/change-password/",
        {"current_password": "StrongPassword123!", "new_password": "BrandNewPassword123!"},
        format="json",
    )
    assert ok_res.status_code == 200
    user.refresh_from_db()
    assert user.check_password("BrandNewPassword123!") is True


@pytest.mark.django_db
def test_rbac_admin_and_manager_permissions(auth_client, admin_client, user, admin_user):
    forbidden_res = auth_client.get("/api/v1/auth/users/")
    assert forbidden_res.status_code == 403
    assert forbidden_res.json()["success"] is False

    allowed_res = admin_client.get("/api/v1/auth/users/")
    assert allowed_res.status_code == 200
    assert allowed_res.json()["success"] is True
    assert len(allowed_res.json()["data"]) >= 1

    factory = APIRequestFactory()
    perm = IsManagerOrAdmin()
    req_user = factory.get("/")
    req_user.user = user
    assert perm.has_permission(req_user, None) is False

    req_admin = factory.get("/")
    req_admin.user = admin_user
    assert perm.has_permission(req_admin, None) is True
