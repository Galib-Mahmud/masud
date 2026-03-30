from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsOwnerOrReadOnly(BasePermission):
    """
    Object-level permission: only the owner of a post can edit/delete it.
    Read (GET, HEAD, OPTIONS) is allowed for anyone.
    """
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj.user == request.user


class IsAuthenticatedOrGuestReadOnly(BasePermission):
    """
    Unauthenticated users can read (list/retrieve) but not write.
    """
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return request.user and request.user.is_authenticated
