from django.db import migrations, models


def remap_legacy_categories(apps, schema_editor):
    ProjectImage = apps.get_model("realty", "ProjectImage")
    ProjectImage.objects.filter(category="general").update(category="gallery")
    ProjectImage.objects.filter(category="").update(category="gallery")


def noop_reverse(apps, schema_editor):
    ProjectImage = apps.get_model("realty", "ProjectImage")
    ProjectImage.objects.filter(category="gallery").update(category="general")


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0028_projectimage_overview_floorplan_categories"),
    ]

    operations = [
        migrations.AlterField(
            model_name="projectimage",
            name="category",
            field=models.CharField(
                blank=True,
                choices=[
                    ("overview", "Overview"),
                    ("details", "Details"),
                    ("floorplan", "Price & Plans"),
                    ("amenities", "Amenities"),
                    ("clubhouse", "Clubhouse"),
                    ("pool", "Pool"),
                    ("gym", "Gym"),
                    ("garden", "Garden"),
                    ("kids", "Kids area"),
                    ("sports", "Sports"),
                    ("parking", "Parking"),
                    ("gallery", "Gallery"),
                    ("exterior", "Exterior"),
                    ("lobby", "Lobby"),
                    ("bedroom", "Bedroom"),
                    ("living", "Living"),
                    ("kitchen", "Kitchen"),
                    ("bathroom", "Bathroom"),
                    ("balcony", "Balcony"),
                    ("location", "Location"),
                    ("masterplan", "Master Plan"),
                ],
                default="gallery",
                help_text="Website section this photo belongs to (Overview, Price & Plans, Gallery…).",
                max_length=20,
            ),
        ),
        migrations.RunPython(remap_legacy_categories, noop_reverse),
    ]
