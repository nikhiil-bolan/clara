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
from .models import User, AuthSession, Subscription
from .serializers import RegisterSerializer, LoginSerializer, RefreshSerializer, UserSerializer
from .security import hash_password, verify_password, create_access_token, create_refresh_token, hash_refresh_token

class LoginThrottle(ScopedRateThrottle): scope = "auth_login"
class RegisterThrottle(ScopedRateThrottle): scope = "auth_register"
class RefreshThrottle(ScopedRateThrottle): scope = "auth_refresh"
class LogoutThrottle(ScopedRateThrottle): scope = "auth_logout"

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
@permission_classes([AllowAny])
@throttle_classes([LogoutThrottle])
def logout(request):
    serializer = RefreshSerializer(data=request.data); serializer.is_valid(raise_exception=True)
    AuthSession.objects.filter(refresh_token_hash=hash_refresh_token(serializer.validated_data["refresh_token"]), revoked_at__isnull=True).update(revoked_at=timezone.now())
    return Response(status=204)

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def usage_summary(request):
    from django.db.models import Count
    from processing.models import ProcessingJob
    from processing.bulk_models import BulkFile
    now = timezone.now()
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    jobs = ProcessingJob.objects.filter(document__owner=request.user, created_at__gte=start, status="completed")
    bulk_files = BulkFile.objects.filter(batch__owner=request.user, created_at__gte=start, status="completed")
    operations = jobs.count() + bulk_files.count()
    words = sum(len((job.input_text or "").split()) for job in jobs.only("input_text").iterator())
    words += sum(len((item.document.current_text or "").split()) for item in bulk_files.select_related("document").iterator() if item.document_id)
    plan = request.user.plan if request.user.plan in {"free", "pro"} else "free"
    allowance = {"free": 700, "pro": 5000}[plan]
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
    return Response({
        "plans": [
            {"id": "free", "name": "Free", "words_per_operation": 700, "bulk_processing": False, "price": None, "currency": None},
            {"id": "pro", "name": "Pro", "words_per_operation": 5000, "bulk_processing": True, "bulk_word_limit": 5000, "price": None, "currency": None},
        ],
        "billing_enabled": False,
        "message": "Checkout will be enabled after the payment provider, merchant account and published prices are configured.",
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
        "billing_portal_enabled": False,
    })

