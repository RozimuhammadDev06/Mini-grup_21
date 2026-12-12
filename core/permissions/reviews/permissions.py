from rest_framework.permissions import SAFE_METHODS, BasePermission

from core.models import UserRole


def is_moderator(user):
    return bool(
        user and user.is_authenticated
        and (user.is_staff or user.role in (UserRole.MANAGER, UserRole.ADMIN))
    )


class IsModerator(BasePermission):
    def has_permission(self, request, view):
        return is_moderator(request.user)


class IsOwnerOrModerator(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        is_owner = obj.user_id == request.user.id
        if request.method == "DELETE":
            return is_owner or is_moderator(request.user)
        return is_owner
