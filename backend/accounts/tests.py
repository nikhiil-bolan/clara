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

from accounts.models import Subscription
from accounts.subscriptions import sync_subscription_entitlement

class SubscriptionEntitlementTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="billing@example.com", password_hash="unused", plan="free")
        self.subscription = Subscription.objects.create(
            user=self.user, provider="test-provider", provider_subscription_id="sub_test_001",
            plan="pro", status="incomplete",
        )

    def test_only_active_or_trialing_subscription_grants_pro(self):
        sync_subscription_entitlement(self.subscription)
        self.user.refresh_from_db()
        self.assertEqual(self.user.plan, "free")
        self.subscription.status = "active"
        self.subscription.save(update_fields=["status"])
        sync_subscription_entitlement(self.subscription)
        self.user.refresh_from_db()
        self.assertEqual(self.user.plan, "pro")

    def test_canceled_subscription_removes_pro_entitlement(self):
        self.subscription.status = "active"
        self.subscription.save(update_fields=["status"])
        sync_subscription_entitlement(self.subscription)
        self.subscription.status = "canceled"
        self.subscription.save(update_fields=["status"])
        sync_subscription_entitlement(self.subscription)
        self.user.refresh_from_db()
        self.assertEqual(self.user.plan, "free")
