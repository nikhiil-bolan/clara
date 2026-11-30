from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from redis import Redis
from qdrant_client import QdrantClient

from app.core.config import settings
from app.db.session import engine

router = APIRouter(prefix="/api/v1/system", tags=["System"])


def _check_postgres() -> dict:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "connected"}


def _check_redis() -> dict:
    client = Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2, decode_responses=True)
    try:
        if client.ping() is not True:
            raise RuntimeError("Redis ping did not return PONG")
        return {"status": "connected"}
    finally:
        client.close()


def _check_qdrant() -> dict:
    client = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None, timeout=3)
    try:
        client.get_collections()
        return {"status": "connected"}
    finally:
        client.close()


@router.get("/health", summary="Dependency health")
def dependency_health():
    checks = {}
    for name, check in (("postgresql", _check_postgres), ("redis", _check_redis), ("qdrant", _check_qdrant)):
        try:
            checks[name] = check()
        except Exception as exc:
            # Do not expose connection strings, credentials, or raw exception details.
            checks[name] = {"status": "unavailable", "error": type(exc).__name__}

    healthy = all(item["status"] == "connected" for item in checks.values())
    payload = {"status": "healthy" if healthy else "degraded", "checks": checks}
    return JSONResponse(status_code=200 if healthy else 503, content=payload)
