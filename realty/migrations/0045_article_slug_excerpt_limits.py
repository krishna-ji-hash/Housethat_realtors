from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0044_content_slug_redirect"),
    ]

    operations = [
        migrations.AlterField(
            model_name="article",
            name="slug",
            field=models.SlugField(max_length=180, unique=True),
        ),
        migrations.AlterField(
            model_name="article",
            name="excerpt",
            field=models.TextField(blank=True, help_text="Card/search summary. Maximum 100 words."),
        ),
        migrations.AlterField(
            model_name="articlerevision",
            name="excerpt",
            field=models.TextField(blank=True),
        ),
        migrations.AlterField(
            model_name="articleslugredirect",
            name="old_slug",
            field=models.SlugField(max_length=180, unique=True),
        ),
    ]
