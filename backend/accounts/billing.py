import hashlib
import hmac
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlparse

from django.conf import settings
from django.utils.dateparse import parse_datetime
from django.utils import timezone

from .models import Subscription
from .subscriptions import sync_subscription_entitlement


def paddle_api_base():
    return "https://sandbox-api.paddle.com" if settings.PADDLE_ENVIRONMENT == "sandbox" else "https://api.paddle.com"


def paddle_request(method, path, payload=None):
    if not settings.PADDLE_API_KEY:
        raise RuntimeError("Paddle billing is not configured on the server.")
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        paddle_api_base() + path,
        data=body,
        method=method,
        headers={"Authorization": f"Bearer {settings.PADDLE_API_KEY}", "Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # Never expose provider response bodies or credentials to the client.
        raise RuntimeError(f"Paddle request failed with HTTP {exc.code}.") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError("Paddle is temporarily unreachable. Please retry.") from exc


def verify_paddle_signature(raw_body: bytes, signature_header: str) -> bool:
    secret = settings.PADDLE_WEBHOOK_SECRET
    if not secret or not signature_header:
        return False
    values = {}
    for part in signature_header.split(";"):
        if "=" in part:
            key, value = part.strip().split("=", 1)
            values.setdefault(key, []).append(value)
    timestamps = values.get("ts", [])
    signatures = values.get("h1", [])
    if not timestamps or not signatures:
        return False
    timestamp = timestamps[0]
    try:
        if abs(time.time() - int(timestamp)) > 300:
            return False
    except ValueError:
        return False
    signed_payload = timestamp.encode("utf-8") + b":" + raw_body
    expected = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, candidate) for candidate in signatures)


def _parse_period(data, key):
    value = (data.get("current_billing_period") or {}).get(key)
    return parse_datetime(value) if isinstance(value, str) else None


def process_paddle_event(event):
    event_type = event.get("event_type", "")
    data = event.get("data") or {}
    if not event_type.startswith("subscription."):
        return
    subscription_id = data.get("id")
    if not subscription_id:
        return
    custom = data.get("custom_data") or {}
    user_id = custom.get("user_id")
    occurred_at_raw = event.get("occurred_at")
    occurred_at = parse_datetime(occurred_at_raw) if isinstance(occurred_at_raw, str) else None
    if occurred_at is None or timezone.is_naive(occurred_at):
        raise ValueError("Paddle subscription event is missing a valid occurred_at timestamp.")
    existing = Subscription.objects.select_for_update().filter(
        provider="paddle", provider_subscription_id=subscription_id
    ).first()
    # Paddle may deliver notifications out of order. Subscription.updated_at
    # records the last accepted provider event time for Paddle subscriptions.
    if existing and existing.provider_event_occurred_at and occurred_at <= existing.provider_event_occurred_at:
        return
    if not user_id and existing:
        user_id = str(existing.user_id)
    if not user_id:
        customer_id = data.get("customer_id")
        if customer_id:
            existing = Subscription.objects.filter(provider="paddle", provider_customer_id=customer_id).first()
            if existing:
                user_id = str(existing.user_id)
    if not user_id:
        raise ValueError("Paddle subscription event did not identify a CLARA account.")
    # Never grant access from custom_data alone. Resolve the entitlement from the
    # actual Paddle price attached to the signed subscription event.
    configured_prices = {}
    for price_id, configured_plan in (
        (settings.PADDLE_PRICE_PRO_MONTHLY, "pro"),
        (settings.PADDLE_PRICE_PRO_ANNUAL, "pro"),
        (settings.PADDLE_PRICE_PLUS_MONTHLY, "plus"),
        (settings.PADDLE_PRICE_PLUS_ANNUAL, "plus"),
    ):
        if not price_id:
            continue
        previous_plan = configured_prices.get(price_id)
        if previous_plan is not None and previous_plan != configured_plan:
            raise ValueError("A Paddle price ID cannot be assigned to multiple CLARA plans.")
        configured_prices[price_id] = configured_plan
    items = data.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("Paddle subscription event is missing its purchased price.")
    purchased_plans = set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Paddle subscription event contains an invalid item.")
        price = item.get("price")
        price_id = price.get("id") if isinstance(price, dict) else item.get("price_id")
        resolved_plan = configured_prices.get(price_id)
        if resolved_plan is None:
            raise ValueError("Paddle subscription contains a price that is not configured for CLARA.")
        purchased_plans.add(resolved_plan)
    if len(purchased_plans) != 1:
        raise ValueError("Paddle subscription contains conflicting CLARA plan prices.")
    plan = purchased_plans.pop()
    declared_plan = custom.get("plan")
    if declared_plan is not None and declared_plan != plan:
        raise ValueError("Paddle subscription metadata does not match its purchased price.")
    if plan == "plus" and (settings.CLARA_PLUS_WORD_LIMIT <= 5000 or settings.CLARA_PLUS_BULK_WORD_LIMIT <= 5000):
        raise ValueError("Plus entitlements are not configured; refusing to grant Plus access.")
    from .models import User
    user = User.objects.filter(pk=user_id).first()
    if user is None:
        raise ValueError("Paddle subscription event references an unknown CLARA account.")
    raw_status = data.get("status", "incomplete")
    allowed = {"incomplete", "trialing", "active", "past_due", "canceled", "unpaid", "paused"}
    subscription_status = raw_status if raw_status in allowed else "incomplete"
    subscription, _ = Subscription.objects.update_or_create(
        provider="paddle",
        provider_subscription_id=subscription_id,
        defaults={
            "user": user,
            "provider_customer_id": data.get("customer_id") or (existing.provider_customer_id if existing else None),
            "plan": plan,
            "status": subscription_status,
            "current_period_start": _parse_period(data, "starts_at"),
            "current_period_end": _parse_period(data, "ends_at"),
            "cancel_at_period_end": bool(data.get("scheduled_change") and data["scheduled_change"].get("action") == "cancel"),
            "provider_event_occurred_at": occurred_at,
        },
    )
    sync_subscription_entitlement(subscription)


def is_safe_paddle_url(value):
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and (host == "paddle.com" or host.endswith(".paddle.com") or host in settings.PADDLE_CHECKOUT_ALLOWED_HOSTS)
