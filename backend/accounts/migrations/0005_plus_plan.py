from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_billing_webhook_event")]
    operations = [
        migrations.AlterField(
            model_name="user",
            name="plan",
            field=models.CharField(choices=[("free", "Free"), ("pro", "Pro"), ("plus", "Plus")], default="free", max_length=16),
        ),
        migrations.AlterField(
            model_name="subscription",
            name="plan",
            field=models.CharField(choices=[("pro", "Pro"), ("plus", "Plus")], max_length=16),
        ),
    ]
