import uuid
from django.db import models

class User(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=320, unique=True, db_index=False)
    password_hash = models.CharField(max_length=255)
    display_name = models.CharField(max_length=120, null=True, blank=True)
    status = models.CharField(max_length=24, default="active")
    # Paid plan access is granted only after a trusted billing/admin entitlement is verified.
    plan = models.CharField(max_length=16, choices=[("free", "Free"), ("pro", "Pro"), ("plus", "Plus")], default="free")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    class Meta:
        db_table = "users"

class AuthSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, db_column="user_id", related_name="auth_sessions", db_index=False)
    refresh_token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        db_table = "auth_sessions"
        indexes = [models.Index(fields=["user"], name="ix_auth_sessions_user_id")]


class Subscription(models.Model):
    STATUS = [(value, value) for value in ("incomplete", "trialing", "active", "past_due", "canceled", "unpaid", "paused")]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="subscriptions")
    provider = models.CharField(max_length=32)
    provider_customer_id = models.CharField(max_length=128, null=True, blank=True)
    provider_subscription_id = models.CharField(max_length=128, unique=True)
    plan = models.CharField(max_length=16, choices=[("pro", "Pro"), ("plus", "Plus")])
    status = models.CharField(max_length=24, choices=STATUS, default="incomplete")
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    cancel_at_period_end = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    # For Paddle subscriptions this stores the last accepted provider event occurred_at.
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "subscriptions"
        indexes = [models.Index(fields=["user", "status"], name="ix_sub_user_status")]


class BillingWebhookEvent(models.Model):
    event_id = models.CharField(max_length=128, primary_key=True)
    event_type = models.CharField(max_length=96)
    payload_sha256 = models.CharField(max_length=64)
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "billing_webhook_events"
