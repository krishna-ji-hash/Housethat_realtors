from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0013_article_editorial"),
    ]

    operations = [
        migrations.AddField(
            model_name="companypage",
            name="contact_hero_image",
            field=models.ImageField(blank=True, upload_to="company/"),
        ),
        migrations.AddField(
            model_name="companypage",
            name="contact_hero_title",
            field=models.CharField(blank=True, default="Get in Touch", max_length=120),
        ),
        migrations.AddField(
            model_name="companypage",
            name="contact_hero_subtitle",
            field=models.CharField(
                blank=True,
                default="We are here to help you with all your real estate queries. Reach out to our experts and we'll get back to you shortly.",
                max_length=280,
            ),
        ),
    ]
