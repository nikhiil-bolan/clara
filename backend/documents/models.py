import uuid
from django.db import models
from accounts.models import User

class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, db_column="owner_id", related_name="documents", db_index=False)
    title = models.CharField(max_length=240)
    original_text = models.TextField(null=True, blank=True)
    current_text = models.TextField(null=True, blank=True)
    character_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = "documents"
        indexes = [models.Index(fields=["owner"], name="ix_documents_owner_id")]

class DocumentVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, db_column="document_id", related_name="versions", db_index=False)
    version_number = models.IntegerField()
    title = models.TextField()
    content = models.TextField()
    character_count = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        db_table = "document_versions"
        constraints = [models.UniqueConstraint(fields=["document", "version_number"], name="uq_document_version_number")]
        indexes = [models.Index(fields=["document"], name="ix_document_versions_document_id")]
        ordering = ["version_number"]
