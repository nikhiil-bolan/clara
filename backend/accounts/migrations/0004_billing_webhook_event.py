from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_subscription")]
    operations = [
        migrations.CreateModel(
            name="BillingWebhookEvent",
            fields=[
                ("event_id", models.CharField(max_length=128, primary_key=True, serialize=False)),
                ("event_type", models.CharField(max_length=96)),
                ("payload_sha256", models.CharField(max_length=64)),
                ("received_at", models.DateTimeField(auto_now_add=True)),
                ("processed_at", models.DateTimeField(null=True, blank=True)),
            ],
            options={"db_table": "billing_webhook_events"},
        ),
    ]
