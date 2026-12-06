from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from processing.bulk_models import BulkBatch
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
