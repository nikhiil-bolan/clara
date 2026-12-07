from django.test import SimpleTestCase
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

