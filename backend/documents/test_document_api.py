from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from documents.models import Document, DocumentVersion


class DocumentAPITests(TestCase):
    def setUp(self):
        self.owner = User.objects.create(email="owner@example.com", password_hash="unused")
        self.other_user = User.objects.create(email="other@example.com", password_hash="unused")
        self.client = APIClient()
        self.client.force_authenticate(self.owner)
        self.collection_url = "/api/v1/documents/"

    def test_create_update_and_list_document_versions(self):
        created = self.client.post(
            self.collection_url,
            {"title": "Research notes", "content": "Original draft."},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        document_id = created.data["id"]
        document = Document.objects.get(pk=document_id)
        self.assertEqual(document.owner_id, self.owner.id)
        self.assertEqual(document.character_count, len("Original draft."))
        self.assertEqual(document.versions.count(), 1)

        detail = self.client.get(f"{self.collection_url}{document_id}")
        self.assertEqual(detail.status_code, 200, f"Document detail route failed: {detail.data!r}")

        updated = self.client.patch(
            f"{self.collection_url}/{document_id}",
            {"title": "Final research notes", "content": "Revised draft with more detail."},
            format="json",
        )
        self.assertEqual(updated.status_code, 200, f"Document update failed: {updated.data!r}")
        document.refresh_from_db()
        self.assertEqual(document.title, "Final research notes")
        self.assertEqual(document.current_text, "Revised draft with more detail.")
        self.assertEqual(document.character_count, len(document.current_text))
        self.assertEqual(document.versions.count(), 2)

        versions = self.client.get(f"{self.collection_url}/{document_id}/versions")
        self.assertEqual(versions.status_code, 200)
        self.assertEqual([item["version_number"] for item in versions.data], [2, 1])

        version_one = self.client.get(f"{self.collection_url}/{document_id}/versions/1")
        self.assertEqual(version_one.status_code, 200)
        self.assertEqual(version_one.data["content"], "Original draft.")

        listing = self.client.get(self.collection_url)
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data["total"], 1)
        self.assertEqual(listing.data["items"][0]["id"], str(document_id))

    def test_user_cannot_read_update_or_delete_another_users_document(self):
        document = Document.objects.create(
            owner=self.other_user,
            title="Private document",
            original_text="Private",
            current_text="Private",
            character_count=7,
        )
        response = self.client.get(f"{self.collection_url}/{document.id}")
        self.assertEqual(response.status_code, 404)

        response = self.client.patch(
            f"{self.collection_url}/{document.id}",
            {"content": "Attempted change"},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

        response = self.client.delete(f"{self.collection_url}/{document.id}")
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Document.objects.filter(pk=document.id).exists())

    def test_owner_can_delete_document_and_its_versions(self):
        document = Document.objects.create(
            owner=self.owner,
            title="Delete me",
            original_text="Draft",
            current_text="Draft",
            character_count=5,
        )
        DocumentVersion.objects.create(
            document=document,
            version_number=1,
            title=document.title,
            content=document.current_text,
            character_count=document.character_count,
        )
        response = self.client.delete(f"{self.collection_url}/{document.id}")
        self.assertEqual(response.status_code, 204, f"Document delete failed: {response.data!r}")
        self.assertFalse(Document.objects.filter(pk=document.id).exists())
        self.assertFalse(DocumentVersion.objects.filter(document_id=document.id).exists())

    def test_blank_document_title_is_rejected(self):
        response = self.client.post(
            self.collection_url,
            {"title": "   ", "content": "Some text"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Document.objects.count(), 0)
