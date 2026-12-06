import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_user_plan"),
        ("documents", "0001_initial"),
        ("processing", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="BulkBatch",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, serialize=False, editable=False)),
                ("action", models.CharField(choices=[("detect", "detect"), ("humanize", "humanize"), ("both", "both")], max_length=16)),
                ("status", models.CharField(choices=[("queued", "queued"), ("processing", "processing"), ("completed", "completed"), ("completed_with_errors", "completed_with_errors"), ("failed", "failed")], default="queued", max_length=32)),
                ("total_files", models.PositiveIntegerField(default=0)),
                ("completed_files", models.PositiveIntegerField(default=0)),
                ("failed_files", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.ForeignKey(to="accounts.user", on_delete=django.db.models.deletion.CASCADE, related_name="bulk_batches")),
            ],
            options={
                "db_table": "bulk_batches",
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="BulkFile",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, serialize=False, editable=False)),
                ("original_name", models.CharField(max_length=255)),
                ("relative_path", models.CharField(max_length=1024)),
                ("file", models.FileField(upload_to="clara/bulk/%Y/%m/%d/")),
                ("status", models.CharField(choices=[("queued", "queued"), ("extracting", "extracting"), ("processing", "processing"), ("completed", "completed"), ("failed", "failed")], default="queued", max_length=24)),
                ("operation", models.CharField(default="detect", max_length=16)),
                ("extracted_characters", models.PositiveIntegerField(default=0)),
                ("result_text", models.TextField(blank=True, null=True)),
                ("result_metadata", models.JSONField(blank=True, null=True)),
                ("error_message", models.TextField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("batch", models.ForeignKey(to="processing.bulkbatch", on_delete=django.db.models.deletion.CASCADE, related_name="files")),
                ("document", models.ForeignKey(blank=True, null=True, to="documents.document", on_delete=django.db.models.deletion.SET_NULL)),
            ],
            options={
                "db_table": "bulk_files",
                "ordering": ["created_at"],
            },
        ),
    ]
