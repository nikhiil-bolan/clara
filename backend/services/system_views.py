from django.conf import settings
from django.db import connection
from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
import redis
from qdrant_client import QdrantClient
@api_view(["GET"])
@permission_classes([AllowAny])
def system_info(request):
    return Response({"application":"CLARA","environment":"development" if settings.DEBUG else "production","ai_inference":"claude_api" if settings.CLAUDE_API_KEY and settings.CLAUDE_MODEL else "not_configured","features":["ai_detector","ai_remover","human_language_rewrite"]})
@api_view(["GET"])
@permission_classes([AllowAny])
def dependency_health(request):
    checks={}
    try:
        with connection.cursor() as c:c.execute("SELECT 1")
        checks["postgresql"]={"status":"connected"}
    except Exception as e:checks["postgresql"]={"status":"unavailable","error":type(e).__name__}
    try:
        client=redis.Redis.from_url(settings.REDIS_URL,socket_connect_timeout=2,socket_timeout=2)
        checks["redis"]={"status":"connected"} if client.ping() else {"status":"unavailable"}; client.close()
    except Exception as e:checks["redis"]={"status":"unavailable","error":type(e).__name__}
    try:
        client=QdrantClient(url=settings.QDRANT_URL,api_key=settings.QDRANT_API_KEY or None,timeout=3); client.get_collections(); client.close(); checks["qdrant"]={"status":"connected"}
    except Exception as e:checks["qdrant"]={"status":"unavailable","error":type(e).__name__}
    healthy=all(v["status"]=="connected" for v in checks.values())
    return Response({"status":"healthy" if healthy else "degraded","checks":checks},status=200 if healthy else 503)
