from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User


class AuthenticationFlowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.password = "A-strong-test-password-482!"
        self.register_payload = {
            "email": "Clara.Test@Example.com",
            "password": self.password,
            "display_name": "Test User",
        }

    def test_register_normalizes_email_and_returns_tokens(self):
        response = self.client.post("/api/v1/auth/register", self.register_payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["user"]["email"], "clara.test@example.com")
        self.assertIn("access_token", response.data)
        self.assertIn("refresh_token", response.data)
        self.assertEqual(User.objects.count(), 1)

    def test_register_rejects_short_password(self):
        payload = {**self.register_payload, "password": "short"}
        response = self.client.post("/api/v1/auth/register", payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    def test_login_and_me_require_valid_access_token(self):
        self.client.post("/api/v1/auth/register", self.register_payload, format="json")
        self.client.credentials()
        login = self.client.post(
            "/api/v1/auth/login",
            {"email": "clara.test@example.com", "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access_token']}")
        me = self.client.get("/api/v1/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["email"], "clara.test@example.com")

    def test_refresh_rotates_refresh_token_and_old_token_cannot_be_reused(self):
        register = self.client.post("/api/v1/auth/register", self.register_payload, format="json")
        old_refresh = register.data["refresh_token"]
        refreshed = self.client.post("/api/v1/auth/refresh", {"refresh_token": old_refresh}, format="json")
        self.assertEqual(refreshed.status_code, 200)
        self.assertNotEqual(refreshed.data["refresh_token"], old_refresh)
        reused = self.client.post("/api/v1/auth/refresh", {"refresh_token": old_refresh}, format="json")
        self.assertEqual(reused.status_code, 401)

    def test_logout_revokes_refresh_token(self):
        register = self.client.post("/api/v1/auth/register", self.register_payload, format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {register.data['access_token']}")
        response = self.client.post("/api/v1/auth/logout")
        self.assertEqual(response.status_code, 204)
        self.client.credentials()
        reused = self.client.post(
            "/api/v1/auth/refresh",
            {"refresh_token": register.data["refresh_token"]},
            format="json",
        )
        self.assertEqual(reused.status_code, 401)
