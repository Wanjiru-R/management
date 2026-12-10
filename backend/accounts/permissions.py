from rest_framework.permissions import BasePermission

from .models import User

R = User.Role


def role_required(*roles):
    """Build a DRF permission class allowing only the given roles (admin always allowed).

    Usage:  permission_classes = [role_required(R.DOCTOR, R.NURSE)]
    """

    class _RolePermission(BasePermission):
        def has_permission(self, request, view):
            u = request.user
            return bool(
                u
                and u.is_authenticated
                and (u.role == R.ADMIN or u.role in roles)
            )

    _RolePermission.__name__ = "Role_" + "_".join(roles)
    return _RolePermission


IsAdmin = role_required()
IsFrontDesk = role_required(R.RECEPTIONIST)
IsClinical = role_required(R.NURSE, R.DOCTOR)
IsDoctor = role_required(R.DOCTOR)
IsPharmacy = role_required(R.PHARMACIST)
IsBilling = role_required(R.CASHIER)