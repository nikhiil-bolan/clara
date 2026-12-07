from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0005_plus_plan"),
    ]

    operations = [
        migrations.AddField(
            model_name="subscription",
            name="provider_event_occurred_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
