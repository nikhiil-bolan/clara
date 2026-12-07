from django.conf import settings
from django.db import connection
from django.core.cache import cache
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
import redis
from qdrant_client import QdrantClient


@api_view(["GET"])
@permission_classes([AllowAny])
def system_info(request):
    return Response({
        "application": "CLARA",
        "environment": settings.DJANGO_ENV,
        "ai_inference": "claude_api" if settings.CLAUDE_API_KEY and settings.CLAUDE_MODEL else "not_configured",
        "features": ["ai_detector", "ai_remover", "human_language_rewrite", "vocabulary_enhance"],
    })


class DependencyHealthThrottle(ScopedRateThrottle):
    scope = "dependency_health"

@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([DependencyHealthThrottle])
def dependency_health(request):
    checks = {}

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        checks["postgresql"] = {"status": "connected", "required": True}
    except Exception as exc:
        checks["postgresql"] = {"status": "unavailable", "required": True, "error": type(exc).__name__}

    redis_client = redis.Redis.from_url(
        settings.REDIS_URL,
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    try:
        redis_client.ping()
        checks["redis"] = {"status": "connected", "required": True}
    except Exception as exc:
        checks["redis"] = {"status": "unavailable", "required": True, "error": type(exc).__name__}
    finally:
        redis_client.close()

    try:
        cache.set("dependency-health-probe", "ok", timeout=5)
        checks["rate_limit_cache"] = {"status": "connected" if cache.get("dependency-health-probe") == "ok" else "unavailable", "required": True}
    except Exception as exc:
        checks["rate_limit_cache"] = {"status": "unavailable", "required": True, "error": type(exc).__name__}

    # Qdrant is intentionally optional and is not used by the current workflows.
    qdrant_client = QdrantClient(
        url=settings.QDRANT_URL,
        api_key=settings.QDRANT_API_KEY or None,
        timeout=3,
    )
    try:
        qdrant_client.get_collections()
        checks["qdrant"] = {"status": "connected", "required": False}
    except Exception as exc:
        checks["qdrant"] = {
            "status": "optional_unavailable",
            "required": False,
            "error": type(exc).__name__,
        }
    finally:
        qdrant_client.close()

    required_healthy = all(
        checks[name]["status"] == "connected"
        for name in ("postgresql", "redis", "rate_limit_cache")
    )
    return Response(
        {
            "status": "healthy" if required_healthy else "degraded",
            "checks": checks,
        },
        status=200 if required_healthy else 503,
    )
