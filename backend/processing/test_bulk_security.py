from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from documents.models import Document
from processing.bulk_models import BulkBatch, BulkFile
from processing.bulk_tasks import run_bulk_humanize
from unittest.mock import AsyncMock, patch
from processing.bulk_views import clean_path


class BulkAccessAndPathTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.free_user = User.objects.create(email="free@example.com", password_hash="unused")
        self.pro_user = User.objects.create(email="pro@example.com", password_hash="unused", plan="pro")
        self.other_pro_user = User.objects.create(email="other@example.com", password_hash="unused", plan="pro")

    def test_free_plan_cannot_create_bulk_batch(self):
        self.client.force_authenticate(self.free_user)
        response = self.client.post("/api/v1/bulk/jobs", {"action": "detect"}, format="multipart")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(BulkBatch.objects.count(), 0)

    def test_invalid_action_is_rejected(self):
        self.client.force_authenticate(self.pro_user)
        response = self.client.post("/api/v1/bulk/jobs", {"action": "unknown"}, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(BulkBatch.objects.count(), 0)

    def test_batch_is_not_visible_to_another_pro_user(self):
        batch = BulkBatch.objects.create(owner=self.pro_user, action="detect", total_files=1)
        self.client.force_authenticate(self.other_pro_user)
        response = self.client.get(f"/api/v1/bulk/jobs/{batch.id}")
        self.assertEqual(response.status_code, 404)

    def test_windows_separators_are_normalized_before_traversal_check(self):
        self.assertEqual(clean_path("folder\\report.txt"), "folder/report.txt")

    def test_parent_traversal_is_rejected_for_windows_and_posix_paths(self):
        for path in ("../secret.txt", r"..\\secret.txt", r"folder\\..\\secret.txt"):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    clean_path(path)

    def test_absolute_paths_are_rejected(self):
        for path in ("/etc/passwd", r"C:\\Users\\test.txt"):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    clean_path(path)


class BulkResultRetentionTests(TestCase):
    def test_humanize_keeps_existing_detection_metadata(self):
        user = User.objects.create(email="bulk-results@example.com", password_hash="unused", plan="pro")
        batch = BulkBatch.objects.create(owner=user, action="both", total_files=1)
        document = Document.objects.create(owner=user, title="sample.txt", original_text="source", current_text="source", character_count=6)
        item = BulkFile.objects.create(
            batch=batch, original_name="sample.txt", relative_path="sample.txt",
            document=document, status="completed", operation="both",
            result_metadata={"detection": {"score": 0.91}},
        )
        with patch("processing.bulk_tasks.run_feature", new_callable=AsyncMock, return_value=("rewritten", {"provider": "test"})):
            run_bulk_humanize.run(str(item.id))
        item.refresh_from_db()
        self.assertEqual(item.result_text, "rewritten")
        self.assertEqual(item.result_metadata["detection"], {"score": 0.91})
        self.assertEqual(item.result_metadata["humanization"], {"provider": "test"})
        self.assertEqual(item.status, "completed")
