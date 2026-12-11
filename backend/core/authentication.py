# core/authentication.py
from rest_framework_simplejwt.authentication import JWTAuthentication

from .audit import set_current_user


class AuditJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None:
            set_current_user(result[0])
        return result