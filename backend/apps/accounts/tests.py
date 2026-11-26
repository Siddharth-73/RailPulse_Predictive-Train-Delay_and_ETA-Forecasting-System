from django.core import mail
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import AccountActionToken, User


@override_settings(
    ADMIN_EMAIL="admin@railpulse.test",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"registration": "100/hour", "login": "100/minute", "verification": "100/hour", "password_reset": "100/hour"}},
)
class AccountsAuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_public_registration_creates_inactive_user_and_verifies_email(self):
        resp = self.client.post(
            "/api/auth/register/",
            {
                "email": "traveler@example.com",
                "password": "StrongPassword123!",
                "password_confirmation": "StrongPassword123!",
                "role": "ADMIN",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        user = User.objects.get(email="traveler@example.com")
        self.assertFalse(user.is_active)
        self.assertEqual(user.role, User.Role.USER)
        self.assertFalse(user.is_staff)
        self.assertEqual(len(mail.outbox), 1)

        # Extract token from email link
        body = mail.outbox[0].body
        token = body.split("token=")[1].split()[0]

        # Login before verification fails.
        login_before = self.client.post(
            "/api/auth/login/",
            {"email": "traveler@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_before.status_code, 400)

        # Verify email activates user
        verify = self.client.post("/api/auth/verify-email/", {"token": token}, format="json")
        self.assertEqual(verify.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_active)

        # Verification activates the email, then the owner sets a password
        # through the reset link.
        user.refresh_from_db()
        self.assertFalse(user.has_usable_password())
        reset = self.client.post("/api/auth/password-reset/", {"email": "traveler@example.com"}, format="json")
        self.assertEqual(reset.status_code, 200)
        reset_token = mail.outbox[-1].body.split("token=")[1].split()[0]
        confirm_reset = self.client.post(
            "/api/auth/password-reset/confirm/",
            {
                "token": reset_token,
                "password": "NewStrongPassword123!",
                "password_confirmation": "NewStrongPassword123!",
            },
            format="json",
        )
        self.assertEqual(confirm_reset.status_code, 200)

        login_after = self.client.post(
            "/api/auth/login/",
            {"email": "traveler@example.com", "password": "NewStrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_after.status_code, 200)
        self.assertEqual(login_after.data["user"]["role"], "USER")

        # Regular user cannot access admin analytics
        analytics = self.client.get("/api/analytics/admin-summary/")
        self.assertEqual(analytics.status_code, 403)

    def test_configured_admin_can_access_analytics(self):
        admin_user = User.objects.create_superuser(
            email="admin@railpulse.test",
            password="AdminPassword123!",
        )
        self.client.force_authenticate(user=admin_user)
        resp = self.client.get("/api/analytics/admin-summary/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("api_usage", resp.data)
        self.assertIn("counts", resp.data)
