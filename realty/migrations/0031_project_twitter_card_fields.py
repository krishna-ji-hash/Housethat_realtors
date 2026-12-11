from django.db import migrations, models
import realty.uploads


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0030_projectimage_banner_category"),
    ]

    operations = [
        migrations.AddField(
            model_name="project",
            name="twitter_title",
            field=models.CharField(blank=True, max_length=170, verbose_name="Twitter title"),
        ),
        migrations.AddField(
            model_name="project",
            name="twitter_description",
            field=models.CharField(blank=True, max_length=300, verbose_name="Twitter description"),
        ),
        migrations.AddField(
            model_name="project",
            name="twitter_image",
            field=models.ImageField(
                blank=True,
                help_text="Leave blank to use the Open Graph / cover image.",
                upload_to=realty.uploads.UploadTo("projects/twitter"),
                verbose_name="Twitter image",
            ),
        ),
    ]
