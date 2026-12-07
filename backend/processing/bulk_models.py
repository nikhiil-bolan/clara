import uuid
from django.conf import settings
from django.db import models

class BulkBatch(models.Model):
    STATUS = [(x, x) for x in ('queued','processing','completed','completed_with_errors','failed')]
    ACTIONS = [('detect','detect'),('humanize','humanize'),('both','both')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='bulk_batches')
    action = models.CharField(max_length=16, choices=ACTIONS)
    status = models.CharField(max_length=32, choices=STATUS, default='queued')
    total_files = models.PositiveIntegerField(default=0)
    completed_files = models.PositiveIntegerField(default=0)
    failed_files = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'bulk_batches'
        ordering = ['-created_at']

class BulkFile(models.Model):
    STATUS = [(x, x) for x in ('queued','extracting','processing','completed','failed')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    batch = models.ForeignKey(BulkBatch, on_delete=models.CASCADE, related_name='files')
    original_name = models.CharField(max_length=255)
    relative_path = models.CharField(max_length=1024)
    file = models.FileField(upload_to='clara/bulk/%Y/%m/%d/')
    status = models.CharField(max_length=24, choices=STATUS, default='queued')
    operation = models.CharField(max_length=16, default='detect')
    document = models.ForeignKey('documents.Document', null=True, blank=True, on_delete=models.SET_NULL)
    extracted_characters = models.PositiveIntegerField(default=0)
    retry_count = models.PositiveSmallIntegerField(default=0)
    result_text = models.TextField(null=True, blank=True)
    result_metadata = models.JSONField(null=True, blank=True)
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        db_table = 'bulk_files'
        ordering = ['created_at']
