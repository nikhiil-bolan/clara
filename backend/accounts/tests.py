from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import User, AuthSession
from accounts.security import create_access_token, create_refresh_token, hash_refresh_token
from accounts.authentication import CLARAJWTAuthentication

class SessionBoundTokenTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="session@example.com", password_hash="unused")
        self.refresh = create_refresh_token()
        self.session = AuthSession.objects.create(user=self.user, refresh_token_hash=hash_refresh_token(self.refresh), expires_at=timezone.now()+timedelta(days=1))

    def test_access_token_contains_session_id(self):
        token = create_access_token(self.user.id, self.session.id)
        from accounts.security import decode_access_token
        self.assertEqual(decode_access_token(token)["sid"], str(self.session.id))

    def test_revoked_session_is_not_accepted(self):
        self.session.revoked_at = timezone.now()
        self.session.save(update_fields=["revoked_at"])
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {create_access_token(self.user.id, self.session.id)}")
        response = client.get("/api/v1/auth/me")
        self.assertEqual(response.status_code, 401)
