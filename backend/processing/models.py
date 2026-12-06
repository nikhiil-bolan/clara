import uuid
from django.db import models
from documents.models import Document

class ProcessingJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, db_column="document_id", related_name="jobs", db_index=False)
    feature = models.CharField(max_length=40)
    status = models.CharField(max_length=24, default="queued")
    input_text = models.TextField()
    output_text = models.TextField(null=True, blank=True)
    result_metadata = models.JSONField(null=True, blank=True)
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        db_table = "processing_jobs"
        indexes = [models.Index(fields=["document"], name="ix_processing_jobs_document_id")]

# Register the additive bulk-processing models with Django's app registry.
from .bulk_models import BulkBatch, BulkFile  # noqa: E402,F401
