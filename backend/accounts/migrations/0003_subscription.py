import uuid
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_user_plan")]
    operations = [
        migrations.CreateModel(
            name="Subscription",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, serialize=False, editable=False)),
                ("provider", models.CharField(max_length=32)),
                ("provider_customer_id", models.CharField(max_length=128, null=True, blank=True)),
                ("provider_subscription_id", models.CharField(max_length=128, unique=True)),
                ("plan", models.CharField(choices=[("pro", "Pro")], max_length=16)),
                ("status", models.CharField(choices=[("incomplete", "incomplete"), ("trialing", "trialing"), ("active", "active"), ("past_due", "past_due"), ("canceled", "canceled"), ("unpaid", "unpaid"), ("paused", "paused")], default="incomplete", max_length=24)),
                ("current_period_start", models.DateTimeField(null=True, blank=True)),
                ("current_period_end", models.DateTimeField(null=True, blank=True)),
                ("cancel_at_period_end", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(to="accounts.user", on_delete=django.db.models.deletion.CASCADE, related_name="subscriptions")),
            ],
            options={"db_table": "subscriptions"},
        ),
        migrations.AddIndex(model_name="subscription", index=models.Index(fields=["user", "status"], name="ix_sub_user_status")),
    ]
