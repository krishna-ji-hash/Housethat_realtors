from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0029_projectimage_page_section_categories"),
    ]

    operations = [
        migrations.AlterField(
            model_name="projectimage",
            name="category",
            field=models.CharField(
                blank=True,
                choices=[
                    ("banner", "Banner"),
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
    ]
