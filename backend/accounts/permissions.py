from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from .models import User


class PasswordChangeNotRequired(BasePermission):
   

    def has_permission(self, request, view):
        user = request.user
        if user and user.is_authenticated and user.must_change_password:
            raise PermissionDenied(
                detail="You must change your temporary password before continuing.",
                code="password_change_required",
            )
        return True


def roles_required(*roles):
   
    class HasRole(BasePermission):
        message = "Your role does not have access to this resource."

        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and user.role in roles)

    HasRole.__name__ = "HasRole_" + "_".join(roles)
    return HasRole


IsAdminRole = roles_required(User.Role.ADMIN)