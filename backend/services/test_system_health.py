from unittest.mock import Mock, patch

from django.test import TestCase
from rest_framework.test import APIClient


class DependencyHealthTests(TestCase):
    @patch("services.system_views.QdrantClient")
    @patch("services.system_views.redis.Redis.from_url")
    def test_optional_qdrant_outage_does_not_degrade_required_services(self, redis_from_url, qdrant_class):
        redis_client = Mock()
        redis_client.ping.return_value = True
        redis_from_url.return_value = redis_client

        qdrant_client = Mock()
        qdrant_client.get_collections.side_effect = RuntimeError("Qdrant is offline")
        qdrant_class.return_value = qdrant_client

        response = APIClient().get("/api/v1/system/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "healthy")
        self.assertEqual(response.data["checks"]["postgresql"]["status"], "connected")
        self.assertEqual(response.data["checks"]["redis"]["status"], "connected")
        self.assertEqual(response.data["checks"]["qdrant"]["status"], "optional_unavailable")
        self.assertFalse(response.data["checks"]["qdrant"]["required"])
        redis_client.close.assert_called_once()
        qdrant_client.close.assert_called_once()

    @patch("services.system_views.QdrantClient")
    @patch("services.system_views.redis.Redis.from_url")
    def test_redis_outage_marks_required_dependency_health_degraded(self, redis_from_url, qdrant_class):
        redis_client = Mock()
        redis_client.ping.side_effect = RuntimeError("Redis is offline")
        redis_from_url.return_value = redis_client
        qdrant_class.return_value = Mock()

        response = APIClient().get("/api/v1/system/health")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["status"], "degraded")
        self.assertEqual(response.data["checks"]["redis"]["status"], "unavailable")
        redis_client.close.assert_called_once()
