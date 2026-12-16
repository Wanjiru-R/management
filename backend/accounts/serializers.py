import secrets
import string

from django.contrib.auth import password_validation
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import User

# The React app uses these labels for its role-based sidebar and dashboards.
UI_ROLE_LABELS = {
    User.Role.ADMIN: "Administrator",
    User.Role.RECEPTIONIST: "Receptionist",
    User.Role.NURSE: "Nurse",
    User.Role.DOCTOR: "Clinician",
    User.Role.PHARMACIST: "Pharmacist",
    User.Role.CASHIER: "Billing Officer",
    User.Role.LAB_TECH: "Lab Technician",  # no screen for this role in the frontend yet
}


def generate_temp_password(length=12):
    alphabet = string.ascii_letters + string.digits
    while True:
        value = "".join(secrets.choice(alphabet) for _ in range(length))
        if (
            any(c.islower() for c in value)
            and any(c.isupper() for c in value)
            and any(c.isdigit() for c in value)
        ):
            return value


class UserSerializer(serializers.ModelSerializer):
    """Read-only representation sent to the frontend."""

    full_name = serializers.CharField(read_only=True)
    role_label = serializers.CharField(source="get_role_display", read_only=True)
    ui_role = serializers.SerializerMethodField()
    initials = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "initials",
            "phone",
            "staff_number",
            "role",
            "role_label",
            "ui_role",
            "license_number",
            "default_room",
            "is_active",
            "must_change_password",
            "date_joined",
        ]
        read_only_fields = fields

    def get_ui_role(self, user):
        return UI_ROLE_LABELS.get(user.role, user.get_role_display())

    def get_initials(self, user):
        return f"{user.first_name[:1]}{user.last_name[:1]}".upper()


class DirectorySerializer(serializers.ModelSerializer):
    """Minimal staff info any signed-in user may see (e.g. the triage 'Forward to' list)."""

    full_name = serializers.CharField(read_only=True)
    role_label = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = ["id", "full_name", "role", "role_label", "default_room"]
        read_only_fields = fields


class StaffWriteSerializer(serializers.ModelSerializer):
    """Used by administrators to create or edit staff accounts."""

    password = serializers.CharField(write_only=True, required=False, style={"input_type": "password"})

    class Meta:
        model = User
        fields = [
            "email",
            "first_name",
            "last_name",
            "phone",
            "staff_number",
            "role",
            "license_number",
            "default_room",
            "is_active",
            "password",
        ]

    def validate_email(self, value):
        value = value.strip().lower()
        qs = User.objects.filter(email__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A staff account with this email already exists.")
        return value

    def validate_staff_number(self, value):
        # staff_number is unique + nullable: store blanks as NULL so they never collide.
        return (value or "").strip() or None

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        email = validated_data.pop("email")
        generated = None
        if not password:
            password = generated = generate_temp_password()
        user = User.objects.create_user(
            email=email, password=password, must_change_password=True, **validated_data
        )
        user._temp_password = generated  # surfaced once by the view
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if password:
            instance.set_password(password)
            instance.must_change_password = True
        instance.save()
        return instance


class ProfileSerializer(serializers.ModelSerializer):
    """What a user may edit about themselves."""

    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone"]


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        if attrs["old_password"] == attrs["new_password"]:
            raise serializers.ValidationError(
                {"new_password": "New password must be different from the current one."}
            )
        password_validation.validate_password(attrs["new_password"], user)
        return attrs

    def save(self):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.must_change_password = False
        user.save(update_fields=["password", "must_change_password"])
        return user


class StaffTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Email + password login. The response also carries the user so the SPA needs no extra call."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role  # informational; permissions always read the DB role
        token["name"] = user.full_name
        return token

    def validate(self, attrs):
        # Be forgiving about email case: swap in the stored spelling before authenticating.
        email = (attrs.get(self.username_field) or "").strip()
        stored = User.objects.filter(email__iexact=email).values_list("email", flat=True).first()
        if stored:
            attrs[self.username_field] = stored
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data