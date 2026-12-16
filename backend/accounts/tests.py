from django.test import TestCase

# Create your tests here.
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import User


def make_user(email, role, password="Str0ng-Pass-123", must_change=False, **extra):
    return User.objects.create_user(
        email=email,
        password=password,
        first_name=extra.pop("first_name", "Test"),
        last_name=extra.pop("last_name", role.title()),
        role=role,
        must_change_password=must_change,
        **extra,
    )


class AuthTests(APITestCase):
    def setUp(self):
        self.admin = make_user("admin@mediflow.health", User.Role.ADMIN, first_name="Alex", last_name="Morgan")
        self.nurse = make_user("nurse@mediflow.health", User.Role.NURSE)

    def login(self, email, password="Str0ng-Pass-123"):
        return self.client.post(reverse("login"), {"email": email, "password": password}, format="json")

    def auth(self, response):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")

    def test_login_returns_tokens_and_user(self):
        res = self.login("ADMIN@mediflow.health")  # email case is forgiven
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["user"]["ui_role"], "Administrator")
        self.assertEqual(res.data["user"]["initials"], "AM")
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.last_login_ip)

    def test_bad_password_is_401(self):
        self.assertEqual(self.login("admin@mediflow.health", "nope").status_code, 401)

    def test_inactive_user_cannot_login(self):
        self.nurse.is_active = False
        self.nurse.save()
        self.assertEqual(self.login("nurse@mediflow.health").status_code, 401)

    def test_temporary_password_blocks_everything_but_me_and_change_password(self):
        make_user("new@mediflow.health", User.Role.DOCTOR, must_change=True)
        res = self.login("new@mediflow.health")
        self.auth(res)
        blocked = self.client.get(reverse("staff-directory"))
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.data["detail"].code, "password_change_required")
        me = self.client.get(reverse("me"))
        self.assertEqual(me.status_code, 200)
        self.assertTrue(me.data["must_change_password"])

        change = self.client.post(
            reverse("change-password"),
            {"old_password": "Str0ng-Pass-123", "new_password": "Brand-New-Pass-456"},
            format="json",
        )
        self.assertEqual(change.status_code, 200)
        self.assertFalse(change.data["user"]["must_change_password"])
        # old refresh token is dead, new session works
        old = self.client.post(reverse("token-refresh"), {"refresh": res.data["refresh"]}, format="json")
        self.assertEqual(old.status_code, 401)
        self.auth(change)
        self.assertEqual(self.client.get(reverse("staff-directory")).status_code, 200)

    def test_weak_or_wrong_old_password_rejected(self):
        self.auth(self.login("nurse@mediflow.health"))
        url = reverse("change-password")
        bad_old = self.client.post(url, {"old_password": "x", "new_password": "Brand-New-Pass-456"}, format="json")
        weak = self.client.post(url, {"old_password": "Str0ng-Pass-123", "new_password": "12345678"}, format="json")
        self.assertEqual(bad_old.status_code, 400)
        self.assertEqual(weak.status_code, 400)

    def test_logout_blacklists_refresh_token(self):
        res = self.login("nurse@mediflow.health")
        self.auth(res)
        self.assertEqual(self.client.post(reverse("logout"), {"refresh": res.data["refresh"]}, format="json").status_code, 204)
        again = self.client.post(reverse("token-refresh"), {"refresh": res.data["refresh"]}, format="json")
        self.assertEqual(again.status_code, 401)

    def test_edit_own_profile_but_not_role(self):
        self.auth(self.login("nurse@mediflow.health"))
        res = self.client.patch(reverse("me"), {"phone": "+254700111222", "role": "admin"}, format="json")
        self.assertEqual(res.data["phone"], "+254700111222")
        self.assertEqual(res.data["role"], "nurse")


class StaffManagementTests(APITestCase):
    def setUp(self):
        self.admin = make_user("admin@mediflow.health", User.Role.ADMIN)
        self.nurse = make_user("nurse@mediflow.health", User.Role.NURSE)
        self.doctor = make_user("doc@mediflow.health", User.Role.DOCTOR, default_room="Room 3")

    def as_user(self, email):
        res = self.client.post(reverse("login"), {"email": email, "password": "Str0ng-Pass-123"}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")

    def test_only_admin_can_manage_staff(self):
        self.as_user("nurse@mediflow.health")
        self.assertEqual(self.client.get(reverse("staff-list")).status_code, 403)
        self.assertEqual(self.client.post(reverse("staff-list"), {}, format="json").status_code, 403)

    def test_admin_creates_staff_with_generated_temp_password(self):
        self.as_user("admin@mediflow.health")
        payload = {
            "email": "New.Cashier@Mediflow.Health",
            "first_name": "Jane",
            "last_name": "Kamau",
            "role": "cashier",
            "staff_number": "",
        }
        res = self.client.post(reverse("staff-list"), payload, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["email"], "new.cashier@mediflow.health")
        self.assertEqual(res.data["ui_role"], "Billing Officer")
        self.assertTrue(res.data["must_change_password"])
        temp = res.data["temporary_password"]
        # a second blank staff_number must not collide, a duplicate email must be refused
        again = self.client.post(reverse("staff-list"), {**payload, "email": "other@mediflow.health"}, format="json")
        self.assertEqual(again.status_code, 201)
        dup = self.client.post(reverse("staff-list"), payload, format="json")
        self.assertEqual(dup.status_code, 400)
        # the temp password really works
        self.client.credentials()
        login = self.client.post(reverse("login"), {"email": "new.cashier@mediflow.health", "password": temp}, format="json")
        self.assertEqual(login.status_code, 200)
        self.assertTrue(login.data["user"]["must_change_password"])

    def test_filter_and_search(self):
        self.as_user("admin@mediflow.health")
        res = self.client.get(reverse("staff-list"), {"role": "doctor,nurse"})
        self.assertEqual(res.data["count"], 2)
        res = self.client.get(reverse("staff-list"), {"search": "doc@"})
        self.assertEqual(res.data["count"], 1)

    def test_cannot_deactivate_or_demote_self(self):
        self.as_user("admin@mediflow.health")
        url = reverse("staff-detail", args=[self.admin.pk])
        self.assertEqual(self.client.post(reverse("staff-deactivate", args=[self.admin.pk])).status_code, 400)
        self.assertEqual(self.client.patch(url, {"role": "nurse"}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(url, {"is_active": False}, format="json").status_code, 400)

    def test_deactivated_user_loses_access_immediately(self):
        res = self.client.post(reverse("login"), {"email": "nurse@mediflow.health", "password": "Str0ng-Pass-123"}, format="json")
        nurse_token = res.data["access"]
        self.as_user("admin@mediflow.health")
        self.assertEqual(self.client.post(reverse("staff-deactivate", args=[self.nurse.pk])).status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {nurse_token}")
        self.assertEqual(self.client.get(reverse("me")).status_code, 401)
        refresh = self.client.post(reverse("token-refresh"), {"refresh": res.data["refresh"]}, format="json")
        self.assertEqual(refresh.status_code, 401)

    def test_reset_password_forces_change(self):
        self.as_user("admin@mediflow.health")
        res = self.client.post(reverse("staff-reset-password", args=[self.nurse.pk]))
        self.assertEqual(res.status_code, 200)
        self.client.credentials()
        login = self.client.post(reverse("login"), {"email": "nurse@mediflow.health", "password": res.data["temporary_password"]}, format="json")
        self.assertEqual(login.status_code, 200)
        self.assertTrue(login.data["user"]["must_change_password"])

    def test_directory_available_to_any_staff(self):
        self.as_user("nurse@mediflow.health")
        res = self.client.get(reverse("staff-directory"), {"role": "doctor"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual([u["full_name"] for u in res.data], [self.doctor.full_name])
        self.assertEqual(res.data[0]["default_room"], "Room 3")
        self.assertNotIn("email", res.data[0])