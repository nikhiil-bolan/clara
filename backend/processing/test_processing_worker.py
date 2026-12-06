from unittest.mock import AsyncMock, patch

from django.test import TestCase

from accounts.models import User
from documents.models import Document
from processing.models import ProcessingJob
from services.model_gateway import ModelNotConfigured


class ProcessingWorkerTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="worker@example.com", password_hash="unused")
        self.document = Document.objects.create(
            owner=self.user,
            title="Worker test",
            original_text="Original text",
            current_text="Original text",
            character_count=13,
        )
        self.job = ProcessingJob.objects.create(
            document=self.document,
            feature="ai_remover",
            status="queued",
            input_text="Original text",
        )

    @patch("processing.tasks.run_feature", new_callable=AsyncMock)
    def test_worker_saves_successful_result_and_metadata(self, run_feature):
        run_feature.return_value = (
            "Improved text",
            {"provider": "anthropic", "feature": "ai_remover"},
        )

        from processing.tasks import run_processing_job
        run_processing_job.run(str(self.job.id))

        self.job.refresh_from_db()
        self.assertEqual(self.job.status, "completed")
        self.assertEqual(self.job.output_text, "Improved text")
        self.assertEqual(self.job.result_metadata["provider"], "anthropic")
        self.assertIsNone(self.job.error_message)
        self.assertIsNotNone(self.job.completed_at)
        run_feature.assert_awaited_once_with("ai_remover", "Original text")

    @patch("processing.tasks.run_feature", new_callable=AsyncMock)
    def test_worker_does_not_process_a_completed_job_again(self, run_feature):
        from processing.tasks import run_processing_job
        self.job.status = "completed"
        self.job.output_text = "Already complete"
        self.job.save(update_fields=["status", "output_text"])

        run_processing_job.run(str(self.job.id))

        self.job.refresh_from_db()
        self.assertEqual(self.job.output_text, "Already complete")
        run_feature.assert_not_awaited()

    @patch("processing.tasks.run_feature", new_callable=AsyncMock)
    def test_missing_claude_configuration_marks_job_failed_without_leaking_details(self, run_feature):
        run_feature.side_effect = ModelNotConfigured("secret configuration detail")

        from processing.tasks import run_processing_job
        run_processing_job.run(str(self.job.id))

        self.job.refresh_from_db()
        self.assertEqual(self.job.status, "failed")
        self.assertIn("secret configuration detail", self.job.error_message)
        self.assertIsNone(self.job.output_text)
        self.assertIsNotNone(self.job.completed_at)
