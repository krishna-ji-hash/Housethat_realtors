from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0031_project_twitter_card_fields"),
    ]

    operations = [
        migrations.AlterField(
            model_name="project",
            name="seo_excerpt",
            field=models.CharField(
                blank=True,
                help_text="Blank = meta description / short description. Max 60 words.",
                max_length=600,
            ),
        ),
    ]
