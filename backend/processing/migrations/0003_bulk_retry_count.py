from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("processing", "0002_bulk_processing")]
    operations = [
        migrations.AddField(
            model_name="bulkfile",
            name="retry_count",
            field=models.PositiveSmallIntegerField(default=0),
        ),
    ]
