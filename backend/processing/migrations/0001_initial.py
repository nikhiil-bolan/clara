import uuid
from django.db import migrations, models
import django.db.models.deletion
class Migration(migrations.Migration):
    initial=True
    dependencies=[("documents","0001_initial")]
    operations=[
        migrations.CreateModel(name="ProcessingJob",fields=[("id",models.UUIDField(primary_key=True,default=uuid.uuid4,serialize=False,editable=False)),("feature",models.CharField(max_length=40)),("status",models.CharField(max_length=24,default="queued")),("input_text",models.TextField()),("output_text",models.TextField(null=True,blank=True)),("result_metadata",models.JSONField(null=True,blank=True)),("error_message",models.TextField(null=True,blank=True)),("created_at",models.DateTimeField(auto_now_add=True)),("completed_at",models.DateTimeField(null=True,blank=True)),("document",models.ForeignKey(to="documents.document",db_column="document_id",on_delete=django.db.models.deletion.CASCADE,related_name="jobs",db_index=False))],options={"db_table":"processing_jobs"}),
        migrations.AddIndex(model_name="processingjob",index=models.Index(fields=["document"],name="ix_processing_jobs_document_id")),
    ]
