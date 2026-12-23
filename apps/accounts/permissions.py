"""Role-based and object-level authorization permissions."""

from typing import Any

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView


class IsAdminUserRole(BasePermission):
    """Allow access only to users with the admin role."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(request.user and request.user.is_authenticated and request.user.is_admin)


class IsManagerOrAdmin(BasePermission):
    """Allow access to managers and admins."""

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(request.user and request.user.is_authenticated and request.user.is_manager)


class IsOwnerOrAdmin(BasePermission):
    """Allow read access to authenticated users, and write access only to the owner or admin."""

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        if request.method in SAFE_METHODS:
            return True
        if request.user.is_admin:
            return True
        owner_id = getattr(obj, "owner_id", None)
        return owner_id == request.user.pk
