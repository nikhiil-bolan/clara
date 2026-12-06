import uuid
from django.db import migrations, models
import django.db.models.deletion
class Migration(migrations.Migration):
    initial=True
    dependencies=[("accounts","0001_initial")]
    operations=[
        migrations.CreateModel(name="Document",fields=[("id",models.UUIDField(primary_key=True,default=uuid.uuid4,serialize=False,editable=False)),("title",models.CharField(max_length=240)),("original_text",models.TextField(null=True,blank=True)),("current_text",models.TextField(null=True,blank=True)),("character_count",models.IntegerField(default=0)),("created_at",models.DateTimeField(auto_now_add=True)),("updated_at",models.DateTimeField(auto_now=True)),("owner",models.ForeignKey(to="accounts.user",db_column="owner_id",on_delete=django.db.models.deletion.CASCADE,related_name="documents",db_index=False))],options={"db_table":"documents"}),
        migrations.CreateModel(name="DocumentVersion",fields=[("id",models.UUIDField(primary_key=True,default=uuid.uuid4,serialize=False,editable=False)),("version_number",models.IntegerField()),("title",models.TextField()),("content",models.TextField()),("character_count",models.IntegerField()),("created_at",models.DateTimeField(auto_now_add=True)),("document",models.ForeignKey(to="documents.document",db_column="document_id",on_delete=django.db.models.deletion.CASCADE,related_name="versions",db_index=False))],options={"db_table":"document_versions","ordering":["version_number"]}),
        migrations.AddIndex(model_name="document",index=models.Index(fields=["owner"],name="ix_documents_owner_id")),
        migrations.AddIndex(model_name="documentversion",index=models.Index(fields=["document"],name="ix_document_versions_document_id")),
        migrations.AddConstraint(model_name="documentversion",constraint=models.UniqueConstraint(fields=("document","version_number"),name="uq_document_version_number")),
    ]
