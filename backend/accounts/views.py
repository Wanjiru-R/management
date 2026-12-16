from django.shortcuts import render


from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import User
from .permissions import IsAdminRole, PasswordChangeNotRequired
from .serializers import (
    ChangePasswordSerializer,
    DirectorySerializer,
    ProfileSerializer,
    StaffTokenObtainPairSerializer,
    StaffWriteSerializer,
    UserSerializer,
    generate_temp_password,
)


# --------------------------------------------------------------------------- helpers
def get_client_ip(request):
    """Best-effort client IP for the audit field (behind Render/nginx the proxy sets the header)."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def blacklist_all_tokens(user):
    """Invalidate every refresh token the user holds (password change/reset, deactivation)."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


# --------------------------------------------------------------------------- authentication
class LoginView(TokenObtainPairView):
    """POST {email, password} -> {access, refresh, user}"""

    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = StaffTokenObtainPairSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            User.objects.filter(pk=response.data["user"]["id"]).update(
                last_login_ip=get_client_ip(request)
            )
        return response


class LogoutView(APIView):
    """POST {refresh} -> 204. Blacklists the refresh token so it cannot be used again."""

    permission_classes = [IsAuthenticated]  # allowed even while a password change is pending

    def post(self, request):
        refresh = request.data.get("refresh")
        if not refresh:
            return Response({"refresh": "This field is required."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            RefreshToken(refresh).blacklist()
        except TokenError:
            pass  # already expired or blacklisted: the goal (logged out) is met
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """GET the signed-in user; PATCH {first_name, last_name, phone} to edit own profile."""

    permission_classes = [IsAuthenticated]  # the SPA needs this to learn must_change_password

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = ProfileSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    """
    POST {old_password, new_password}. Clears must_change_password, revokes all old refresh
    tokens and returns a fresh token pair so the current session carries on.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        blacklist_all_tokens(user)
        refresh = StaffTokenObtainPairSerializer.get_token(user)
        return Response(
            {
                "refresh": str(refresh),
                "access": str(refresh.access_token),
                "user": UserSerializer(user).data,
            }
        )


# --------------------------------------------------------------------------- staff management
class UserViewSet(viewsets.ModelViewSet):
    """
    Administrator-only staff management.

    GET    /staff/?role=doctor&is_active=true&search=wanjiku&ordering=last_name
    POST   /staff/                       create (returns temporary_password when generated)
    GET    /staff/<id>/
    PATCH  /staff/<id>/                  edit details, role, is_active
    POST   /staff/<id>/deactivate/       disable the account (no hard delete: records keep their author)
    POST   /staff/<id>/activate/
    POST   /staff/<id>/reset-password/   issue a new temporary password
    """

    queryset = User.objects.all()
    permission_classes = [IsAuthenticated, PasswordChangeNotRequired, IsAdminRole]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["first_name", "last_name", "email", "staff_number", "phone"]
    ordering_fields = ["first_name", "last_name", "role", "date_joined"]
    lookup_value_regex = "[0-9a-fA-F-]{36}"
    http_method_names = ["get", "post", "patch", "head", "options"]  # no PUT / DELETE

    def get_serializer_class(self):
        if self.action in ("create", "partial_update"):
            return StaffWriteSerializer
        return UserSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        role = self.request.query_params.get("role")
        if role:
            qs = qs.filter(role__in=role.split(","))
        active = self.request.query_params.get("is_active")
        if active in ("true", "false"):
            qs = qs.filter(is_active=(active == "true"))
        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        data = UserSerializer(user).data
        if getattr(user, "_temp_password", None):
            data["temporary_password"] = user._temp_password  # shown once, never stored in plain text
        return Response(data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        user = self.get_object()
        if user.pk == request.user.pk:
            data = request.data
            if "role" in data and data["role"] != user.role:
                return Response({"role": "You cannot change your own role."}, status=400)
            if "is_active" in data and data["is_active"] in (False, "false", "False", 0, "0"):
                return Response({"is_active": "You cannot deactivate your own account."}, status=400)
        serializer = self.get_serializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        if "password" in request.data:
            blacklist_all_tokens(user)
        return Response(UserSerializer(user).data)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        user = self.get_object()
        if user.pk == request.user.pk:
            return Response({"detail": "You cannot deactivate your own account."}, status=400)
        user.is_active = False
        user.save(update_fields=["is_active"])
        blacklist_all_tokens(user)
        return Response(UserSerializer(user).data)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        user = self.get_object()
        user.is_active = True
        user.save(update_fields=["is_active"])
        return Response(UserSerializer(user).data)

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        user = self.get_object()
        temporary = generate_temp_password()
        user.set_password(temporary)
        user.must_change_password = True
        user.save(update_fields=["password", "must_change_password"])
        blacklist_all_tokens(user)
        return Response({"user": UserSerializer(user).data, "temporary_password": temporary})


class StaffDirectoryView(ListAPIView):
    """
    GET /staff/directory/?role=doctor,nurse
    Any signed-in user can list active colleagues (for 'Forward to', 'Call next' room pickers).
    """

    serializer_class = DirectorySerializer
    pagination_class = None

    def get_queryset(self):
        qs = User.objects.filter(is_active=True)
        role = self.request.query_params.get("role")
        if role:
            qs = qs.filter(role__in=role.split(","))
        return qs