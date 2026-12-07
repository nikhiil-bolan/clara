from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import User, AuthSession, BillingWebhookEvent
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

    def test_logout_revokes_current_access_session(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {create_access_token(self.user.id, self.session.id)}")
        response = client.post("/api/v1/auth/logout")
        self.assertEqual(response.status_code, 204)
        self.session.refresh_from_db()
        self.assertIsNotNone(self.session.revoked_at)
        self.assertEqual(client.get("/api/v1/auth/me").status_code, 401)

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

    def test_active_plus_subscription_grants_plus_entitlement(self):
        self.subscription.plan = "plus"
        self.subscription.status = "active"
        self.subscription.save(update_fields=["plan", "status"])
        sync_subscription_entitlement(self.subscription)
        self.user.refresh_from_db()
        self.assertEqual(self.user.plan, "plus")

    def test_canceled_subscription_removes_pro_entitlement(self):
        self.subscription.status = "active"
        self.subscription.save(update_fields=["status"])
        sync_subscription_entitlement(self.subscription)
        self.subscription.status = "canceled"
        self.subscription.save(update_fields=["status"])
        sync_subscription_entitlement(self.subscription)
        self.user.refresh_from_db()
        self.assertEqual(self.user.plan, "free")

    def test_canceling_plus_falls_back_to_another_active_pro_subscription(self):
        self.subscription.status = "active"
        self.subscription.save(update_fields=["status"])
        pro_subscription = Subscription.objects.create(
            user=self.user, provider="test-provider",
            provider_subscription_id="sub_test_pro_fallback", plan="pro", status="active",
        )
        pro_subscription.created_at = timezone.now() - timedelta(days=1)
        pro_subscription.save(update_fields=["created_at"])
        self.subscription.plan = "plus"
        self.subscription.save(update_fields=["plan"])
        sync_subscription_entitlement(self.subscription)
        self.user.refresh_from_db()
        self.assertEqual(self.user.plan, "plus")
        self.subscription.status = "canceled"
        self.subscription.save(update_fields=["status"])
        sync_subscription_entitlement(self.subscription)
        self.user.refresh_from_db()
        self.assertEqual(self.user.plan, "pro")

import hashlib, hmac, json, time
from django.test import override_settings

class PaddleWebhookTests(TestCase):
    @override_settings(PADDLE_WEBHOOK_SECRET="test-webhook-secret", PADDLE_PRICE_PRO_MONTHLY="pri_test_pro_monthly")
    def test_signed_subscription_event_grants_plan_and_is_idempotent(self):
        user = User.objects.create(email="paddle@example.com", password_hash="unused", plan="free")
        payload = {
            "event_id": "evt_test_001",
            "occurred_at": "2026-12-06T10:00:00Z",
            "event_type": "subscription.created",
            "data": {
                "id": "sub_paddle_test_001",
                "customer_id": "ctm_test_001",
                "status": "active",
                "custom_data": {"user_id": str(user.id), "plan": "pro"},
                "items": [{"price": {"id": "pri_test_pro_monthly"}, "quantity": 1}],
                "current_billing_period": {"starts_at": "2026-12-01T00:00:00Z", "ends_at": "2027-01-01T00:00:00Z"},
            },
        }
        raw = json.dumps(payload).encode("utf-8")
        timestamp = str(int(time.time()))
        digest = hmac.new(b"test-webhook-secret", timestamp.encode() + b":" + raw, hashlib.sha256).hexdigest()
        header = f"ts={timestamp};h1={digest}"
        client = APIClient()
        first = client.generic("POST", "/api/v1/auth/billing/paddle/webhook", raw, content_type="application/json", HTTP_PADDLE_SIGNATURE=header)
        self.assertEqual(first.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.plan, "pro")
        duplicate = client.generic("POST", "/api/v1/auth/billing/paddle/webhook", raw, content_type="application/json", HTTP_PADDLE_SIGNATURE=header)
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(BillingWebhookEvent.objects.filter(pk="evt_test_001").count(), 1)

    @override_settings(
        PADDLE_WEBHOOK_SECRET="test-webhook-secret",
        PADDLE_PRICE_PRO_MONTHLY="pri_test_pro_monthly",
        PADDLE_PRICE_PLUS_MONTHLY="pri_test_plus_monthly",
        CLARA_PLUS_WORD_LIMIT=10000,
        CLARA_PLUS_BULK_WORD_LIMIT=10000,
    )
    def test_plus_entitlement_is_resolved_from_purchased_price(self):
        user = User.objects.create(email="plus-paddle@example.com", password_hash="unused", plan="free")
        payload = {
            "event_id": "evt_plus_test_001",
            "occurred_at": "2026-12-06T10:00:00Z",
            "event_type": "subscription.created",
            "data": {
                "id": "sub_plus_paddle_test_001",
                "customer_id": "ctm_plus_test_001",
                "status": "active",
                "custom_data": {"user_id": str(user.id), "plan": "plus"},
                "items": [{"price": {"id": "pri_test_plus_monthly"}, "quantity": 1}],
            },
        }
        raw = json.dumps(payload).encode("utf-8")
        timestamp = str(int(time.time()))
        digest = hmac.new(b"test-webhook-secret", timestamp.encode() + b":" + raw, hashlib.sha256).hexdigest()
        client = APIClient()
        response = client.generic(
            "POST", "/api/v1/auth/billing/paddle/webhook", raw,
            content_type="application/json",
            HTTP_PADDLE_SIGNATURE=f"ts={timestamp};h1={digest}",
        )
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.plan, "plus")

    @override_settings(PADDLE_WEBHOOK_SECRET="test-webhook-secret", PADDLE_PRICE_PRO_MONTHLY="pri_test_pro_monthly")
    def test_webhook_cannot_grant_plus_using_pro_price_and_metadata(self):
        user = User.objects.create(email="spoofed-plus@example.com", password_hash="unused", plan="free")
        payload = {
            "event_id": "evt_spoofed_plus_001",
            "occurred_at": "2026-12-06T10:00:00Z",
            "event_type": "subscription.created",
            "data": {
                "id": "sub_spoofed_plus_001",
                "customer_id": "ctm_spoofed_plus_001",
                "status": "active",
                "custom_data": {"user_id": str(user.id), "plan": "plus"},
                "items": [{"price": {"id": "pri_test_pro_monthly"}, "quantity": 1}],
            },
        }
        raw = json.dumps(payload).encode("utf-8")
        timestamp = str(int(time.time()))
        digest = hmac.new(b"test-webhook-secret", timestamp.encode() + b":" + raw, hashlib.sha256).hexdigest()
        client = APIClient()
        response = client.generic(
            "POST", "/api/v1/auth/billing/paddle/webhook", raw,
            content_type="application/json",
            HTTP_PADDLE_SIGNATURE=f"ts={timestamp};h1={digest}",
        )
        self.assertEqual(response.status_code, 400)
        user.refresh_from_db()
        self.assertEqual(user.plan, "free")
        self.assertFalse(BillingWebhookEvent.objects.filter(pk="evt_spoofed_plus_001").exists())


    @override_settings(PADDLE_WEBHOOK_SECRET="test-webhook-secret", PADDLE_PRICE_PRO_MONTHLY="pri_test_pro_monthly")
    def test_out_of_order_older_subscription_event_cannot_overwrite_newer_state(self):
        user = User.objects.create(email="paddle-order@example.com", password_hash="unused", plan="free")
        client = APIClient()

        def send(event_id, occurred_at, event_status):
            payload = {
                "event_id": event_id,
                "event_type": "subscription.updated",
                "occurred_at": occurred_at,
                "data": {
                    "id": "sub_paddle_order_001",
                    "customer_id": "ctm_paddle_order_001",
                    "status": event_status,
                    "custom_data": {"user_id": str(user.id), "plan": "pro"},
                    "items": [{"price": {"id": "pri_test_pro_monthly"}, "quantity": 1}],
                },
            }
            raw = json.dumps(payload).encode("utf-8")
            timestamp = str(int(time.time()))
            digest = hmac.new(b"test-webhook-secret", timestamp.encode() + b":" + raw, hashlib.sha256).hexdigest()
            return client.generic(
                "POST", "/api/v1/auth/billing/paddle/webhook", raw,
                content_type="application/json",
                HTTP_PADDLE_SIGNATURE=f"ts={timestamp};h1={digest}",
            )

        newer = send("evt_paddle_newer_001", "2026-12-06T12:00:00Z", "active")
        self.assertEqual(newer.status_code, 200)
        older = send("evt_paddle_older_001", "2026-12-06T11:00:00Z", "canceled")
        self.assertEqual(older.status_code, 200)
        subscription = Subscription.objects.get(provider_subscription_id="sub_paddle_order_001")
        self.assertEqual(subscription.status, "active")
        user.refresh_from_db()
        self.assertEqual(user.plan, "pro")

    @override_settings(PADDLE_WEBHOOK_SECRET="test-webhook-secret")
    def test_invalid_webhook_signature_is_rejected(self):
        client = APIClient()
        response = client.generic("POST", "/api/v1/auth/billing/paddle/webhook", b"{}", content_type="application/json", HTTP_PADDLE_SIGNATURE="ts=1;h1=invalid")
        self.assertEqual(response.status_code, 401)

from unittest.mock import patch

class PaddleCheckoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="checkout@example.com", password_hash="unused", plan="free")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    @override_settings(PADDLE_API_KEY="test-api-key", PADDLE_WEBHOOK_SECRET="test-webhook-secret", PADDLE_PRICE_PRO_MONTHLY="pri_test_monthly")
    @patch("accounts.views.paddle_request")
    def test_monthly_checkout_returns_trusted_paddle_url(self, request):
        request.return_value = {"data": {"checkout": {"url": "https://checkout.paddle.com/checkout/test"}}}
        response = self.client.post("/api/v1/auth/billing/checkout", {"interval": "monthly"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["checkout_url"], "https://checkout.paddle.com/checkout/test")
        request.assert_called_once()
        self.assertTrue(request.call_args.args[2]["enable_checkout"])
        self.assertEqual(request.call_args.args[2]["collection_mode"], "automatic")

    @override_settings(PADDLE_API_KEY="test-api-key", PADDLE_WEBHOOK_SECRET="test-webhook-secret", PADDLE_PRICE_PRO_MONTHLY="pri_test_monthly")
    @patch("accounts.views.paddle_request")
    def test_checkout_rejects_untrusted_redirect_hosts(self, request):
        request.return_value = {"data": {"checkout": {"url": "https://attacker.example/checkout"}}}
        response = self.client.post("/api/v1/auth/billing/checkout", {"interval": "monthly"}, format="json")
        self.assertEqual(response.status_code, 502)

    @override_settings(PADDLE_API_KEY="test-api-key", PADDLE_WEBHOOK_SECRET="test-webhook-secret", PADDLE_PRICE_PLUS_MONTHLY="pri_plus_monthly", CLARA_PLUS_WORD_LIMIT=10000, CLARA_PLUS_BULK_WORD_LIMIT=10000)
    @patch("accounts.views.paddle_request")
    def test_plus_monthly_checkout_uses_plus_price_and_plan_metadata(self, request):
        request.return_value = {"data": {"checkout": {"url": "https://checkout.paddle.com/checkout/plus"}}}
        response = self.client.post("/api/v1/auth/billing/checkout", {"interval": "monthly", "plan": "plus"}, format="json")
        self.assertEqual(response.status_code, 200)
        payload = request.call_args.args[2]
        self.assertEqual(payload["items"][0]["price_id"], "pri_plus_monthly")
        self.assertEqual(payload["custom_data"]["plan"], "plus")

    def test_plus_checkout_is_disabled_without_approved_entitlements(self):
        response = self.client.post("/api/v1/auth/billing/checkout", {"interval": "monthly", "plan": "plus"}, format="json")
        self.assertEqual(response.status_code, 503)

    def test_pro_user_cannot_create_duplicate_checkout(self):
        self.user.plan = "pro"
        self.user.save(update_fields=["plan"])
        response = self.client.post("/api/v1/auth/billing/checkout", {"interval": "monthly"}, format="json")
        self.assertEqual(response.status_code, 409)

class PlusPlanCatalogTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    @override_settings(
        CLARA_PLUS_WORD_LIMIT=12000,
        CLARA_PLUS_BULK_WORD_LIMIT=0,
        PADDLE_API_KEY="test-api-key",
        PADDLE_WEBHOOK_SECRET="test-webhook-secret",
        PADDLE_PRICE_PLUS_MONTHLY="pri_plus_monthly",
    )
    def test_plus_catalog_hides_partial_entitlements(self):
        response = self.client.get("/api/v1/auth/plans")
        self.assertEqual(response.status_code, 200)
        plus = next(plan for plan in response.data["plans"] if plan["id"] == "plus")
        self.assertFalse(plus["available"])
        self.assertIsNone(plus["words_per_operation"])
        self.assertFalse(plus["bulk_processing"])
        self.assertIsNone(plus["bulk_word_limit"])
        self.assertFalse(response.data["plus_monthly_enabled"])

    @override_settings(
        CLARA_PLUS_WORD_LIMIT=12000,
        CLARA_PLUS_BULK_WORD_LIMIT=20000,
        PADDLE_API_KEY="test-api-key",
        PADDLE_WEBHOOK_SECRET="test-webhook-secret",
        PADDLE_PRICE_PLUS_MONTHLY="pri_plus_monthly",
    )
    def test_plus_catalog_exposes_only_approved_higher_limits(self):
        response = self.client.get("/api/v1/auth/plans")
        self.assertEqual(response.status_code, 200)
        plus = next(plan for plan in response.data["plans"] if plan["id"] == "plus")
        self.assertTrue(plus["available"])
        self.assertEqual(plus["words_per_operation"], 12000)
        self.assertTrue(plus["bulk_processing"])
        self.assertEqual(plus["bulk_word_limit"], 20000)
        self.assertTrue(response.data["plus_monthly_enabled"])

