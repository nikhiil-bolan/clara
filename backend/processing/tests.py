from django.test import SimpleTestCase, TestCase
from processing.bulk_views import clean_path, validate_file_signature, extracted_word_count
from services.feature_pipeline import _validate_text_output

class BulkUploadValidationTests(SimpleTestCase):
    def test_rejects_parent_directory_paths(self):
        with self.assertRaises(ValueError):
            clean_path("../secret.txt")

    def test_rejects_absolute_paths(self):
        with self.assertRaises(ValueError):
            clean_path("C:/private/secret.txt")

    def test_rejects_pdf_extension_with_non_pdf_content(self):
        with self.assertRaises(ValueError):
            validate_file_signature("fake.pdf", b"not a pdf")

    def test_rejects_invalid_docx_archive(self):
        with self.assertRaises(ValueError):
            validate_file_signature("fake.docx", b"not a zip")

    def test_validates_utf8_text_files(self):
        validate_file_signature("notes.txt", "hello CLARA".encode("utf-8"))
        self.assertEqual(extracted_word_count("notes.txt", b"hello CLARA"), 2)

class FeatureOutputValidationTests(SimpleTestCase):
    def test_rejects_empty_generated_output(self):
        with self.assertRaises(Exception):
            _validate_text_output("source", "  ")

    def test_rejects_excessively_long_generated_output(self):
        with self.assertRaises(Exception):
            _validate_text_output("short", "x" * 5000)

from asgiref.sync import async_to_sync
from unittest.mock import AsyncMock, patch
from services.feature_pipeline import run_feature

class VocabularyAndQualityTests(SimpleTestCase):
    @patch("services.feature_pipeline.generate_text", new_callable=AsyncMock)
    @patch("services.feature_pipeline.evaluate_preservation", new_callable=AsyncMock)
    def test_vocabulary_feature_runs_preservation_review(self, review, generate):
        generate.return_value = "A more precise sentence."
        review.return_value = {"meaning_status": "preserved", "factual_status": "consistent", "review_required": False, "changed_facts": [], "notes": "No changes detected.", "method": "test", "is_calibrated": False}
        output, metadata = async_to_sync(run_feature)("vocabulary_enhance", "A clear sentence.")
        self.assertEqual(output, "A more precise sentence.")
        self.assertEqual(metadata["preservation_review"]["meaning_status"], "preserved")
        generate.assert_awaited_once()

    @patch("services.feature_pipeline.detect_text", new_callable=AsyncMock)
    def test_detector_uses_uncertain_label_for_close_heuristic_scores(self, detect):
        detect.return_value = {"label": "ai", "ai_probability": 0.52, "human_probability": 0.48, "model_version": "test-model", "confidence": "medium", "explanation": "Mixed signals."}
        _, metadata = async_to_sync(run_feature)("ai_detector", "Some test text.")
        self.assertEqual(metadata["label"], "uncertain")
        self.assertEqual(metadata["confidence"], "low")
        self.assertEqual(metadata["score_type"], "uncalibrated_heuristic_estimate")


from accounts.models import User
from processing.bulk_models import BulkBatch, BulkFile
from rest_framework.test import APIClient
from unittest.mock import patch

class BulkRetryEndpointTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create(email="bulk-owner@example.com", password_hash="unused", plan="pro")
        self.other = User.objects.create(email="bulk-other@example.com", password_hash="unused", plan="pro")
        self.batch = BulkBatch.objects.create(owner=self.owner, action="detect", total_files=1)
        self.item = BulkFile.objects.create(batch=self.batch, original_name="essay.txt", relative_path="essay.txt", status="failed", operation="detect", retry_count=0)
        self.client = APIClient()
        self.client.force_authenticate(user=self.owner)

    @patch("processing.bulk_views.run_bulk_file.delay")
    def test_owner_can_retry_failed_file_and_retry_count_increments(self, enqueue):
        response = self.client.post(f"/api/v1/bulk/jobs/{self.batch.id}/files/{self.item.id}/retry")
        self.assertEqual(response.status_code, 202)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, "queued")
        self.assertEqual(self.item.retry_count, 1)
        enqueue.assert_called_once()

    def test_other_user_cannot_retry_file(self):
        self.client.force_authenticate(user=self.other)
        response = self.client.post(f"/api/v1/bulk/jobs/{self.batch.id}/files/{self.item.id}/retry")
        self.assertEqual(response.status_code, 404)

    def test_retry_limit_is_enforced(self):
        self.item.retry_count = 3
        self.item.save(update_fields=["retry_count"])
        response = self.client.post(f"/api/v1/bulk/jobs/{self.batch.id}/files/{self.item.id}/retry")
        self.assertEqual(response.status_code, 429)

from services.quality_checks import protected_detail_warnings

class ProtectedDetailQualityTests(SimpleTestCase):
    def test_flags_missing_numeric_negation_quote_and_url_details(self):
        source = 'Do not ship 12 units. Keep "exact phrase" and https://example.com/policy'
        output = "Ship the units."
        warnings = protected_detail_warnings(source, output)
        self.assertGreaterEqual(len(warnings), 4)

    def test_does_not_flag_preserved_protected_details(self):
        source = 'Do not ship 12 units. Keep "exact phrase" and https://example.com/policy'
        output = 'Do not ship 12 units. Keep "exact phrase" and https://example.com/policy'
        self.assertEqual(protected_detail_warnings(source, output), [])

import io, zipfile

class BulkFailureDownloadTests(TestCase):
    def test_failed_file_explanation_is_in_downloadable_zip(self):
        user = User.objects.create(email="bulk-download@example.com", password_hash="unused", plan="pro")
        batch = BulkBatch.objects.create(owner=user, action="humanize", total_files=1, status="failed", failed_files=1)
        BulkFile.objects.create(
            batch=batch, original_name="draft.txt", relative_path="draft.txt",
            status="failed", operation="humanize", error_message="Claude request timed out.",
        )
        client = APIClient()
        client.force_authenticate(user=user)
        response = client.get(f"/api/v1/bulk/jobs/{batch.id}/download")
        self.assertEqual(response.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            names = archive.namelist()
            self.assertIn("draft_failure.txt", names)
            self.assertIn("Claude request timed out.", archive.read("draft_failure.txt").decode("utf-8"))

from services.model_gateway import evaluate_preservation

class SemanticReviewerTests(SimpleTestCase):
    @patch("services.model_gateway.claude_message", new_callable=AsyncMock)
    def test_parses_structured_semantic_review(self, claude):
        claude.return_value = '{"meaning_status":"preserved","factual_status":"consistent","review_required":false,"changed_facts":[],"notes":"No material changes found."}'
        result = async_to_sync(evaluate_preservation)("Source text.", "Revised text.")
        self.assertEqual(result["meaning_status"], "preserved")
        self.assertEqual(result["factual_status"], "consistent")
        self.assertFalse(result["review_required"])
        self.assertEqual(result["coverage"], "full")

    @patch("services.model_gateway.claude_message", new_callable=AsyncMock)
    def test_rejects_string_boolean_review_flags(self, claude):
        claude.return_value = '{"meaning_status":"preserved","factual_status":"consistent","review_required":"false","changed_facts":[],"notes":"Looks fine."}'
        with self.assertRaises(Exception):
            async_to_sync(evaluate_preservation)("Source text.", "Revised text.")
    @patch("services.model_gateway.claude_message", new_callable=AsyncMock)
    def test_long_text_is_marked_as_partial_review(self, claude):
        claude.return_value = '{"meaning_status":"preserved","factual_status":"consistent","review_required":false,"changed_facts":[],"notes":"Reviewed supplied excerpt."}'
        result = async_to_sync(evaluate_preservation)("x" * 40001, "y" * 40001)
        self.assertEqual(result["coverage"], "partial")
        self.assertTrue(result["review_required"])

from documents.models import Document
from processing.models import ProcessingJob

class ProcessingAccessAndLimitsTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create(email="job-owner@example.com", password_hash="unused", plan="free")
        self.other = User.objects.create(email="job-other@example.com", password_hash="unused", plan="free")
        self.document = Document.objects.create(owner=self.owner, title="Source", original_text="Source text", current_text="Source text", character_count=11)
        self.client = APIClient()
        self.client.force_authenticate(user=self.owner)

    def test_cannot_create_job_for_another_users_document(self):
        response = self.client.post("/api/v1/processing/jobs/", {"feature": "ai_detector", "document_id": str(Document.objects.create(owner=self.other, title="Private", current_text="secret").id), "input_text": "secret"}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_free_word_limit_is_enforced_before_queueing(self):
        response = self.client.post("/api/v1/processing/jobs/", {"feature": "vocabulary_enhance", "document_id": str(self.document.id), "input_text": "word " * 701}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("700 words", response.data["detail"])

    def test_other_user_cannot_read_processing_job(self):
        job = ProcessingJob.objects.create(document=self.document, feature="ai_detector", status="failed", input_text="source")
        self.client.force_authenticate(user=self.other)
        response = self.client.get(f"/api/v1/processing/jobs/{job.id}")
        self.assertEqual(response.status_code, 404)

from services.evaluation import evaluate_detector_records

class DetectorEvaluationMetricTests(SimpleTestCase):
    def test_reports_coverage_and_selective_accuracy_separately(self):
        metrics = evaluate_detector_records([
            {"true_label": "ai", "predicted_label": "ai"},
            {"true_label": "ai", "predicted_label": "uncertain"},
            {"true_label": "human", "predicted_label": "human"},
            {"true_label": "human", "predicted_label": "ai"},
        ])
        self.assertEqual(metrics["coverage"], 0.75)
        self.assertEqual(metrics["selective_accuracy"], 0.6667)
        self.assertEqual(metrics["accuracy_including_abstentions_as_incorrect"], 0.5)
        self.assertEqual(metrics["confusion_matrix"]["ai"]["abstain"], 1)

    def test_rejects_unlabeled_or_invalid_evaluation_records(self):
        with self.assertRaises(ValueError):
            evaluate_detector_records([])
        with self.assertRaises(ValueError):
            evaluate_detector_records([{"true_label": "unknown", "predicted_label": "ai"}])

from django.test import override_settings
from processing.bulk_models import BulkBatch, BulkFile

class PlusEntitlementTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="plus-limits@example.com", password_hash="unused", plan="plus")
        self.document = Document.objects.create(
            owner=self.user, title="Plus source", original_text="word " * 6000,
            current_text="word " * 6000, character_count=30000,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    @override_settings(CLARA_PLUS_WORD_LIMIT=10000)
    @patch("processing.views.run_processing_job.delay")
    def test_plus_single_operation_can_exceed_pro_limit(self, enqueue):
        response = self.client.post(
            "/api/v1/processing/jobs/",
            {"feature": "vocabulary_enhance", "document_id": str(self.document.id), "input_text": "word " * 5001},
            format="json",
        )
        self.assertEqual(response.status_code, 202)
        enqueue.assert_called_once()

    @override_settings(CLARA_PLUS_WORD_LIMIT=5000)
    def test_plus_single_operation_fails_closed_without_higher_limit(self):
        response = self.client.post(
            "/api/v1/processing/jobs/",
            {"feature": "vocabulary_enhance", "document_id": str(self.document.id), "input_text": "short input"},
            format="json",
        )
        self.assertEqual(response.status_code, 503)

    @override_settings(CLARA_PLUS_BULK_WORD_LIMIT=10000)
    @patch("processing.bulk_views.run_bulk_humanize.delay")
    def test_plus_can_humanize_selected_bulk_files(self, enqueue):
        batch = BulkBatch.objects.create(owner=self.user, action="detect", total_files=1, status="completed")
        item = BulkFile.objects.create(
            batch=batch, original_name="essay.txt", relative_path="essay.txt",
            status="completed", operation="detect", document=self.document,
        )
        response = self.client.post(
            f"/api/v1/bulk/jobs/{batch.id}/humanize",
            {"file_ids": [str(item.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 202)
        enqueue.assert_called_once_with(str(item.id))

    @patch("processing.bulk_views.run_bulk_file.delay")
    def test_pro_retry_cannot_bypass_current_bulk_word_limit(self, enqueue):
        self.user.plan = "pro"
        self.user.save(update_fields=["plan"])
        document = Document.objects.create(
            owner=self.user, title="Oversized retry", original_text="word " * 5001,
            current_text="word " * 5001, character_count=25005,
        )
        batch = BulkBatch.objects.create(owner=self.user, action="detect", total_files=1, status="failed")
        item = BulkFile.objects.create(
            batch=batch, original_name="essay.txt", relative_path="essay.txt",
            status="failed", operation="detect", document=document,
        )
        response = self.client.post(f"/api/v1/bulk/jobs/{batch.id}/files/{item.id}/retry")
        self.assertEqual(response.status_code, 400)
        enqueue.assert_not_called()

    @override_settings(CLARA_PLUS_BULK_WORD_LIMIT=5000)
    def test_plus_bulk_humanize_fails_closed_without_higher_limit(self):
        batch = BulkBatch.objects.create(owner=self.user, action="detect", total_files=1, status="completed")
        item = BulkFile.objects.create(
            batch=batch, original_name="essay.txt", relative_path="essay.txt",
            status="completed", operation="detect", document=self.document,
        )
        response = self.client.post(
            f"/api/v1/bulk/jobs/{batch.id}/humanize",
            {"file_ids": [str(item.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 503)

