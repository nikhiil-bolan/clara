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
