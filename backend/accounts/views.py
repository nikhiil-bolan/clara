from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import APIException
from rest_framework.throttling import ScopedRateThrottle
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
import hashlib, json
from urllib.parse import quote
from .models import User, AuthSession, Subscription, BillingWebhookEvent
from .billing import paddle_request, process_paddle_event, verify_paddle_signature, is_safe_paddle_url
from .serializers import RegisterSerializer, LoginSerializer, RefreshSerializer, UserSerializer
from .security import hash_password, verify_password, create_access_token, create_refresh_token, hash_refresh_token

class LoginThrottle(ScopedRateThrottle): scope = "auth_login"
class RegisterThrottle(ScopedRateThrottle): scope = "auth_register"
class RefreshThrottle(ScopedRateThrottle): scope = "auth_refresh"
class LogoutThrottle(ScopedRateThrottle): scope = "auth_logout"
class BillingCheckoutThrottle(ScopedRateThrottle): scope = "billing_checkout"
class BillingPortalThrottle(ScopedRateThrottle): scope = "billing_portal"

class Conflict(APIException): status_code = 409; default_detail = "An account with this email already exists"
def issue_tokens(user):
    refresh = create_refresh_token()
    session = AuthSession.objects.create(user=user, refresh_token_hash=hash_refresh_token(refresh), expires_at=timezone.now()+timedelta(days=settings.REFRESH_TOKEN_DAYS))
    return {"access_token":create_access_token(user.id, session.id),"refresh_token":refresh,"token_type":"bearer","expires_in":settings.ACCESS_TOKEN_MINUTES*60,"user":UserSerializer(user).data}
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([RegisterThrottle])
def register(request):
    serializer = RegisterSerializer(data=request.data); serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    with transaction.atomic():
        if User.objects.filter(email=data["email"]).exists(): raise Conflict()
        user = User.objects.create(email=data["email"], password_hash=hash_password(data["password"]), display_name=data.get("display_name"))
        result = issue_tokens(user)
    return Response(result, status=status.HTTP_201_CREATED)
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([LoginThrottle])
def login(request):
    serializer = LoginSerializer(data=request.data); serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    user = User.objects.filter(email=data["email"].strip().lower()).first()
    if user is None or user.status != "active" or not verify_password(data["password"], user.password_hash): return Response({"detail":"Email or password is incorrect"}, status=401)
    return Response(issue_tokens(user))
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me(request): return Response(UserSerializer(request.user).data)
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([RefreshThrottle])
def refresh(request):
    serializer = RefreshSerializer(data=request.data); serializer.is_valid(raise_exception=True)
    now = timezone.now(); token_hash = hash_refresh_token(serializer.validated_data["refresh_token"])
    with transaction.atomic():
        session = AuthSession.objects.select_for_update().filter(refresh_token_hash=token_hash).first()
        if session is None or session.revoked_at is not None or session.expires_at <= now: return Response({"detail":"Refresh token is invalid or expired"}, status=401)
        user = User.objects.filter(pk=session.user_id, status="active").first()
        if user is None: return Response({"detail":"Account is unavailable"}, status=401)
        session.revoked_at = now; session.save(update_fields=["revoked_at"])
        result = issue_tokens(user)
    return Response(result)
@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([LogoutThrottle])
def logout(request):
    session = request.auth
    if isinstance(session, AuthSession) and session.revoked_at is None:
        session.revoked_at = timezone.now()
        session.save(update_fields=["revoked_at"])
    return Response(status=204)

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def usage_summary(request):
    from processing.models import ProcessingJob
    from processing.bulk_models import BulkFile
    now = timezone.now()
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    jobs = ProcessingJob.objects.filter(document__owner=request.user, created_at__gte=start, status="completed")
    bulk_files = BulkFile.objects.filter(batch__owner=request.user, created_at__gte=start, status="completed")
    operations = jobs.count() + bulk_files.count()
    words = sum(len((job.input_text or "").split()) for job in jobs.only("input_text").iterator())
    words += sum(len((item.document.original_text or "").split()) for item in bulk_files.select_related("document").iterator() if item.document_id)
    plan = request.user.plan if request.user.plan in {"free", "pro", "plus"} else "free"
    allowance = {"free": 700, "pro": 5000, "plus": settings.CLARA_PLUS_WORD_LIMIT}.get(plan, 700)
    return Response({
        "plan": plan, "period_start": start, "operations_completed": operations,
        "single_operations": jobs.count(), "bulk_files_completed": bulk_files.count(),
        "words_processed": words, "words_per_operation": allowance,
        "billing_period": "calendar_month",
        "note": "Usage counts completed signed-in operations and completed bulk files. Word totals are estimates from stored source text, not a billing invoice.",
    })

@api_view(["GET"])
@permission_classes([AllowAny])
def plan_catalog(request):
    plus_limit = settings.CLARA_PLUS_WORD_LIMIT
    plus_bulk_limit = settings.CLARA_PLUS_BULK_WORD_LIMIT
    plus_monthly = bool(settings.PADDLE_API_KEY and settings.PADDLE_WEBHOOK_SECRET and settings.PADDLE_PRICE_PLUS_MONTHLY and plus_limit > 5000 and plus_bulk_limit > 5000)
    plus_annual = bool(settings.PADDLE_API_KEY and settings.PADDLE_WEBHOOK_SECRET and settings.PADDLE_PRICE_PLUS_ANNUAL and plus_limit > 5000 and plus_bulk_limit > 5000)
    plus_entitlements_ready = plus_limit > 5000 and plus_bulk_limit > 5000
    return Response({
        "plans": [
            {"id": "free", "name": "Free", "words_per_operation": 700, "bulk_processing": False, "price": None, "currency": None, "available": True},
            {"id": "pro", "name": "Pro", "words_per_operation": 5000, "bulk_processing": True, "bulk_word_limit": 5000, "price": None, "currency": None, "available": True},
            {"id": "plus", "name": "Plus", "words_per_operation": plus_limit if plus_entitlements_ready else None, "bulk_processing": plus_entitlements_ready, "bulk_word_limit": plus_bulk_limit if plus_entitlements_ready else None, "price": None, "currency": None, "available": plus_monthly or plus_annual, "monthly_enabled": plus_monthly, "annual_enabled": plus_annual},
        ],
        "billing_enabled": bool(settings.PADDLE_API_KEY and settings.PADDLE_WEBHOOK_SECRET and (settings.PADDLE_PRICE_PRO_MONTHLY or settings.PADDLE_PRICE_PRO_ANNUAL)),
        "monthly_enabled": bool(settings.PADDLE_API_KEY and settings.PADDLE_WEBHOOK_SECRET and settings.PADDLE_PRICE_PRO_MONTHLY),
        "annual_enabled": bool(settings.PADDLE_API_KEY and settings.PADDLE_WEBHOOK_SECRET and settings.PADDLE_PRICE_PRO_ANNUAL),
        "plus_monthly_enabled": plus_monthly,
        "plus_annual_enabled": plus_annual,
        "message": "Paid checkout is available only for configured Paddle price IDs and approved plan entitlements.",
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def subscription_summary(request):
    subscription = request.user.subscriptions.order_by("-created_at").first()
    if subscription is None:
        return Response({"plan": request.user.plan, "status": "free", "provider": None, "current_period_start": None, "current_period_end": None, "cancel_at_period_end": False, "billing_portal_enabled": False})
    return Response({
        "plan": request.user.plan, "status": subscription.status, "provider": subscription.provider,
        "current_period_start": subscription.current_period_start,
        "current_period_end": subscription.current_period_end,
        "cancel_at_period_end": subscription.cancel_at_period_end,
        "billing_portal_enabled": bool(settings.PADDLE_API_KEY and subscription.provider_customer_id),
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([BillingCheckoutThrottle])
def create_billing_checkout(request):
    target_plan = request.data.get("plan", "pro")
    if target_plan not in {"pro", "plus"}:
        return Response({"detail": "Choose a valid paid plan."}, status=400)
    if request.user.plan == target_plan or (request.user.plan == "plus" and target_plan == "pro"):
        return Response({"detail": "Your account already has this plan or a higher plan. Use Manage subscription to view your billing."}, status=409)
    interval = request.data.get("interval", "monthly")
    if interval not in {"monthly", "annual"}:
        return Response({"detail": "Choose monthly or annual billing."}, status=400)
    if target_plan == "plus" and (settings.CLARA_PLUS_WORD_LIMIT <= 5000 or settings.CLARA_PLUS_BULK_WORD_LIMIT <= 5000):
        return Response({"detail": "Plus is not available until its higher usage and bulk entitlements are finalized."}, status=503)
    price_id = (settings.PADDLE_PRICE_PRO_MONTHLY if interval == "monthly" else settings.PADDLE_PRICE_PRO_ANNUAL) if target_plan == "pro" else (settings.PADDLE_PRICE_PLUS_MONTHLY if interval == "monthly" else settings.PADDLE_PRICE_PLUS_ANNUAL)
    if not settings.PADDLE_API_KEY or not settings.PADDLE_WEBHOOK_SECRET or not price_id:
        return Response({"detail": "Paddle checkout is not configured for this billing interval yet."}, status=503)
    try:
        result = paddle_request("POST", "/transactions", {
            "items": [{"price_id": price_id, "quantity": 1}],
            "custom_data": {"user_id": str(request.user.id), "plan": target_plan, "billing_interval": interval},
            "collection_mode": "automatic",
            "enable_checkout": True,
            "checkout": {"url": None},
        })
        data = result.get("data") or {}
        checkout_url = (data.get("checkout") or {}).get("url")
        if not checkout_url or not is_safe_paddle_url(checkout_url):
            return Response({"detail": "Paddle did not return a checkout URL. Check the Paddle default payment link and product configuration."}, status=502)
        return Response({"checkout_url": checkout_url})
    except RuntimeError as exc:
        return Response({"detail": str(exc)}, status=502)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([BillingPortalThrottle])
def create_billing_portal(request):
    subscription = request.user.subscriptions.filter(provider="paddle", status__in=["active", "trialing", "past_due"]).order_by("-created_at").first()
    if subscription is None or not subscription.provider_customer_id:
        return Response({"detail": "No active Paddle subscription is available to manage."}, status=404)
    try:
        result = paddle_request("POST", f"/customers/{quote(subscription.provider_customer_id, safe='')}/portal-sessions", {"subscription_ids": [subscription.provider_subscription_id]})
        data = result.get("data") or {}
        urls = data.get("urls") or {}
        portal_url = (urls.get("general") or {}).get("overview")
        if not portal_url or not is_safe_paddle_url(portal_url):
            return Response({"detail": "Paddle did not return a customer portal URL."}, status=502)
        return Response({"portal_url": portal_url})
    except RuntimeError as exc:
        return Response({"detail": str(exc)}, status=502)


@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
def paddle_webhook(request):
    raw = request._request.body
    if len(raw) > 2 * 1024 * 1024:
        return JsonResponse({"detail": "Webhook payload is too large."}, status=413)
    signature = request.META.get("HTTP_PADDLE_SIGNATURE", "")
    if not verify_paddle_signature(raw, signature):
        return JsonResponse({"detail": "Invalid webhook signature."}, status=401)
    try:
        event = json.loads(raw.decode("utf-8"))
        event_id = event.get("event_id")
        event_type = event.get("event_type", "unknown")
        if not isinstance(event_id, str) or not event_id:
            return JsonResponse({"detail": "Missing Paddle event ID."}, status=400)
        digest = hashlib.sha256(raw).hexdigest()
        with transaction.atomic():
            existing = BillingWebhookEvent.objects.filter(pk=event_id).first()
            if existing:
                return JsonResponse({"received": True, "duplicate": True})
            record = BillingWebhookEvent.objects.create(event_id=event_id, event_type=event_type, payload_sha256=digest)
            process_paddle_event(event)
            record.processed_at = timezone.now()
            record.save(update_fields=["processed_at"])
        return JsonResponse({"received": True})
    except (ValueError, TypeError, UnicodeDecodeError) as exc:
        return JsonResponse({"detail": "Invalid Paddle webhook payload."}, status=400)
    except Exception:
        # A 5xx response asks Paddle to retry; do not acknowledge an unprocessed event.
        return JsonResponse({"detail": "Webhook processing failed. The event can be retried."}, status=500)

