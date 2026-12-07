from django.test import TestCase
from rest_framework.test import APIClient
from accounts.models import User
from documents.models import Document, DocumentVersion

class DocumentVersionRestoreTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="owner@example.com", password_hash="not-used")
        self.other = User.objects.create(email="other@example.com", password_hash="not-used")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.document = Document.objects.create(owner=self.user, title="Draft", original_text="Old", current_text="Old", character_count=3)
        DocumentVersion.objects.create(document=self.document, version_number=1, title="Draft", content="Old", character_count=3)

    def test_restore_preserves_current_content_as_a_new_version(self):
        self.document.title = "Edited"
        self.document.current_text = "New text"
        self.document.character_count = 8
        self.document.save()
        response = self.client.post(f"/api/v1/documents/{self.document.id}/versions/1/restore")
        self.assertEqual(response.status_code, 200)
        self.document.refresh_from_db()
        self.assertEqual(self.document.current_text, "Old")
        self.assertTrue(self.document.versions.filter(version_number=2, content="New text").exists())

    def test_other_user_cannot_inspect_or_restore_document_versions(self):
        self.client.force_authenticate(user=self.other)
        response = self.client.get(f"/api/v1/documents/{self.document.id}/versions")
        self.assertEqual(response.status_code, 404)
        response = self.client.post(f"/api/v1/documents/{self.document.id}/versions/1/restore")
        self.assertEqual(response.status_code, 404)

class DocumentCollectionValidationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="library-owner@example.com", password_hash="unused")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_invalid_pagination_returns_400_not_server_error(self):
        response = self.client.get("/api/v1/documents/?limit=not-a-number")
        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.data)

    def test_document_search_and_pagination_are_scoped_to_owner(self):
        Document.objects.create(owner=self.user, title="My draft", original_text="private phrase", current_text="private phrase", character_count=14)
        other = User.objects.create(email="library-other@example.com", password_hash="unused")
        Document.objects.create(owner=other, title="Other draft", original_text="private phrase", current_text="private phrase", character_count=14)
        response = self.client.get("/api/v1/documents/?q=private&limit=1&offset=0")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total"], 1)
        self.assertEqual(len(response.data["items"]), 1)
