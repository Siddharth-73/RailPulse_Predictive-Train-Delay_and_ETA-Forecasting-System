from django.conf import settings
from rest_framework.permissions import BasePermission


class IsConfiguredAdmin(BasePermission):
    """Allow access only to the configured ADMIN_EMAIL superuser with ADMIN role."""

    message = "Administrator access is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and settings.ADMIN_EMAIL
            and user.is_active
            and user.is_staff
            and user.is_superuser
            and user.email.lower() == settings.ADMIN_EMAIL
            and getattr(user, "role", None) == "ADMIN"
        )
