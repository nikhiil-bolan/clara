import uuid
from django.db import migrations, models
import django.db.models.deletion
class Migration(migrations.Migration):
    initial=True
    dependencies=[]
    operations=[
        migrations.CreateModel(name="User",fields=[("id",models.UUIDField(primary_key=True,default=uuid.uuid4,serialize=False,editable=False)),("email",models.EmailField(max_length=320,unique=True)),("password_hash",models.CharField(max_length=255)),("display_name",models.CharField(max_length=120,null=True,blank=True)),("status",models.CharField(max_length=24,default="active")),("created_at",models.DateTimeField(auto_now_add=True)),("updated_at",models.DateTimeField(auto_now=True))],options={"db_table":"users"}),
        migrations.CreateModel(name="AuthSession",fields=[("id",models.UUIDField(primary_key=True,default=uuid.uuid4,serialize=False,editable=False)),("refresh_token_hash",models.CharField(max_length=64,unique=True)),("expires_at",models.DateTimeField()),("revoked_at",models.DateTimeField(null=True,blank=True)),("created_at",models.DateTimeField(auto_now_add=True)),("user",models.ForeignKey(to="accounts.user",db_column="user_id",on_delete=django.db.models.deletion.CASCADE,related_name="auth_sessions",db_index=False))],options={"db_table":"auth_sessions"}),
        migrations.AddIndex(model_name="authsession",index=models.Index(fields=["user"],name="ix_auth_sessions_user_id")),
    ]
