# INTERVIEW TALKING POINT: Permissions are checked AFTER the queryset filter.
# The queryset never returns objects the user cannot see, so a permission
# failure on get_object() means the object simply wasn't found — 404, not 403.
# This dual-layer approach (queryset scope + permission class) prevents IDOR.

from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsProjectOwner(BasePermission):
    """
    Object-level: only the project owner can perform destructive operations.
    Combined with the queryset filter in the view which already scopes to
    projects where user is owner OR member.
    """

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj.owner == request.user


class IsProjectMember(BasePermission):
    """
    Object-level: user must be the owner or an explicit member of the project.
    """

    def has_object_permission(self, request, view, obj):
        return (
            obj.owner == request.user
            or obj.members.filter(pk=request.user.pk).exists()
        )


class IsAdminUser(BasePermission):
    """Platform-level admin (role field, not Django is_staff)."""

    def has_permission(self, request, view):
        return bool(request.user and request.user.role == "ADMIN")


class IsOwnerOrReadOnly(BasePermission):
    """Generic: owner can write, others read-only."""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj.owner == request.user
