import json
from uuid import UUID
import redis
from redis.exceptions import RedisError

from app.core.config import settings

_client = redis.Redis.from_url(settings.redis_url, decode_responses=True)


class QueueUnavailable(RuntimeError):
    pass


def enqueue_processing_job(job_id: UUID) -> None:
    try:
        _client.rpush(settings.processing_queue_name, json.dumps({"job_id": str(job_id)}))
    except RedisError as exc:
        raise QueueUnavailable("Processing queue is temporarily unavailable") from exc


def dequeue_processing_job(timeout_seconds: int = 5) -> UUID | None:
    try:
        item = _client.blpop(settings.processing_queue_name, timeout=timeout_seconds)
    except RedisError as exc:
        raise QueueUnavailable("Processing queue is temporarily unavailable") from exc
    if item is None:
        return None
    payload = json.loads(item[1])
    return UUID(payload["job_id"])


def queue_ping() -> bool:
    return bool(_client.ping())
