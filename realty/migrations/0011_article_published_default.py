from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0010_insights_stories"),
    ]

    operations = [
        migrations.AlterField(
            model_name="article",
            name="published",
            field=models.BooleanField(default=False),
        ),
    ]
