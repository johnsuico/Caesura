from rest_framework.permissions import BasePermission


class IsDirector(BasePermission):
    """Only users with role=director."""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_director)


class IsDirectorOrAssistant(BasePermission):
    """Directors and assistants / section leaders."""

    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated and request.user.is_assistant_or_above
        )
