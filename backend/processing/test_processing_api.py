from unittest.mock import patch

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from documents.models import Document
from processing.models import ProcessingJob


class AuthenticatedProcessingAPITests(TestCase):
    def setUp(self):
        self.free_user = User.objects.create(email="free-processing@example.com", password_hash="unused")
        self.pro_user = User.objects.create(email="pro-processing@example.com", password_hash="unused", plan="pro")
        self.other_user = User.objects.create(email="other-processing@example.com", password_hash="unused")
        self.free_document = self.make_document(self.free_user)
        self.pro_document = self.make_document(self.pro_user)
        self.other_document = self.make_document(self.other_user)
        self.client = APIClient()
        self.url = "/api/v1/processing/jobs/"

    @staticmethod
    def make_document(owner):
        return Document.objects.create(
            owner=owner,
            title="Processing input",
            original_text="Saved source",
            current_text="Saved source",
            character_count=12,
        )

    def submit(self, user, document, text):
        self.client.force_authenticate(user)
        return self.client.post(
            self.url,
            {
                "feature": "ai_remover",
                "document_id": str(document.id),
                "input_text": text,
            },
            format="json",
        )

    @patch("processing.views.run_processing_job.delay")
    def test_free_user_can_submit_exactly_700_words(self, enqueue):
        response = self.submit(self.free_user, self.free_document, " ".join(["word"] * 700))
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["status"], "queued")
        self.assertEqual(ProcessingJob.objects.count(), 1)
        enqueue.assert_called_once()

    @patch("processing.views.run_processing_job.delay")
    def test_free_user_is_rejected_above_700_words_before_queueing(self, enqueue):
        response = self.submit(self.free_user, self.free_document, " ".join(["word"] * 701))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ProcessingJob.objects.count(), 0)
        enqueue.assert_not_called()

    @patch("processing.views.run_processing_job.delay")
    def test_pro_user_can_submit_exactly_5000_words(self, enqueue):
        response = self.submit(self.pro_user, self.pro_document, " ".join(["word"] * 5000))
        self.assertEqual(response.status_code, 202)
        enqueue.assert_called_once()

    @patch("processing.views.run_processing_job.delay")
    def test_pro_user_is_rejected_above_5000_words_before_queueing(self, enqueue):
        response = self.submit(self.pro_user, self.pro_document, " ".join(["word"] * 5001))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ProcessingJob.objects.count(), 0)
        enqueue.assert_not_called()

    @patch("processing.views.run_processing_job.delay")
    @override_settings(CLARA_PLUS_WORD_LIMIT=10000)
    def test_plus_user_can_submit_above_pro_limit(self, enqueue):
        plus_user = User.objects.create(email="plus-processing@example.com", password_hash="unused", plan="plus")
        plus_document = self.make_document(plus_user)
        response = self.submit(plus_user, plus_document, " ".join(["word"] * 5001))
        self.assertEqual(response.status_code, 202)
        enqueue.assert_called_once()

    @patch("processing.views.run_processing_job.delay")
    def test_user_cannot_process_another_users_document(self, enqueue):
        response = self.submit(self.free_user, self.other_document, "A short input.")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(ProcessingJob.objects.count(), 0)
        enqueue.assert_not_called()

    @patch("processing.views.run_processing_job.delay", side_effect=RuntimeError("Redis unavailable"))
    def test_queue_failure_marks_job_failed_and_returns_service_unavailable(self, enqueue):
        response = self.submit(self.free_user, self.free_document, "A short input.")
        self.assertEqual(response.status_code, 503)
        job = ProcessingJob.objects.get()
        self.assertEqual(job.status, "failed")
        self.assertIn("queue unavailable", job.error_message.lower())
        enqueue.assert_called_once()
