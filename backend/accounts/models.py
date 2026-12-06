import uuid
from django.db import models

class User(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=320, unique=True, db_index=False)
    password_hash = models.CharField(max_length=255)
    display_name = models.CharField(max_length=120, null=True, blank=True)
    status = models.CharField(max_length=24, default="active")
    # Set to "pro" only after a trusted billing/admin entitlement is granted.
    plan = models.CharField(max_length=16, choices=[("free", "Free"), ("pro", "Pro")], default="free")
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
