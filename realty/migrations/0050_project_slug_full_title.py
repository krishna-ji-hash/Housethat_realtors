from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0049_location_sector_cms"),
    ]

    operations = [
        migrations.AlterField(
            model_name="project",
            name="slug",
            field=models.SlugField(max_length=180, unique=True),
        ),
        migrations.AlterField(
            model_name="contentslugredirect",
            name="old_slug",
            field=models.SlugField(max_length=180),
        ),
    ]
