from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0045_article_slug_excerpt_limits"),
    ]

    operations = [
        migrations.AddField(
            model_name="article",
            name="banner_image",
            field=models.ImageField(
                blank=True,
                help_text="Top hero banner on the article page. WebP only.",
                upload_to="articles/banner/",
            ),
        ),
        migrations.AlterField(
            model_name="article",
            name="image",
            field=models.ImageField(
                blank=True,
                help_text="Article image: Insights cards + image above the article body.",
                upload_to="articles/",
            ),
        ),
    ]
