from django.db import migrations, models


DISCLAIMER_BODY = """
<h2 id="property-information">1. Property Information</h2>
<p>Listings on this website describe projects as recorded in our catalog. Prices, configurations, areas, possession timelines, RERA numbers and images are indicative and may change without notice. Please confirm every detail with the developer and the relevant RERA authority before making a decision.</p>
<h2 id="images-and-tools">2. Images and Website Tools</h2>
<p>Images may be artistic impressions and are not an offer, contract or guarantee. EMI, comparison and ROI tools give illustrations only and are not financial advice.</p>
<h2 id="independent-verification">3. Independent Verification</h2>
<p>HouseThat Realtors is not responsible for decisions made solely on the basis of website content. Have counsel review this disclaimer before public launch.</p>
""".strip()


AMENITIES = [
    ("clubhouse", "Clubhouse"),
    ("pool", "Swimming Pool"),
    ("gym", "Gymnasium"),
    ("garden", "Landscaped Gardens"),
    ("kids", "Kids Play Area"),
    ("sports", "Sports Facilities"),
    ("hall", "Multipurpose Hall"),
    ("security", "24x7 Security"),
    ("parking", "Covered Parking"),
    ("power", "Power Backup"),
    ("jogging", "Jogging Track"),
    ("lift", "High-Speed Lifts"),
    ("rainwater", "Rainwater Harvesting"),
    ("pet", "Pet Friendly"),
]


def seed_content(apps, schema_editor):
    CompanyPage = apps.get_model("realty", "CompanyPage")
    AmenityCatalog = apps.get_model("realty", "AmenityCatalog")
    CompanyPage.objects.filter(disclaimer_body="").update(disclaimer_body=DISCLAIMER_BODY)
    for order, (kind, name) in enumerate(AMENITIES):
        AmenityCatalog.objects.get_or_create(
            name=name,
            defaults={"kind": kind, "display_order": order},
        )


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0047_listing_rent_labels"),
    ]

    operations = [
        migrations.AddField(
            model_name="companypage",
            name="disclaimer_body",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="companypage",
            name="disclaimer_effective",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="companypage",
            name="disclaimer_hero_subtitle",
            field=models.CharField(
                blank=True,
                default="Important information about property listings, prices and website tools.",
                max_length=280,
            ),
        ),
        migrations.AddField(
            model_name="companypage",
            name="disclaimer_hero_title",
            field=models.CharField(blank=True, default="Disclaimer", max_length=120),
        ),
        migrations.AddField(
            model_name="companypage",
            name="disclaimer_seo_description",
            field=models.CharField(blank=True, max_length=300),
        ),
        migrations.AddField(
            model_name="companypage",
            name="disclaimer_seo_title",
            field=models.CharField(blank=True, max_length=170),
        ),
        migrations.AddField(
            model_name="companypage",
            name="disclaimer_updated",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name="AmenityCatalog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=80, unique=True)),
                (
                    "kind",
                    models.CharField(
                        choices=[
                            ("clubhouse", "Clubhouse"),
                            ("pool", "Swimming Pool"),
                            ("gym", "Gymnasium"),
                            ("garden", "Landscaped Gardens"),
                            ("kids", "Kids Play Area"),
                            ("sports", "Sports Facilities"),
                            ("hall", "Multipurpose Hall"),
                            ("security", "24x7 Security"),
                            ("parking", "Covered Parking"),
                            ("power", "Power Backup"),
                            ("jogging", "Jogging Track"),
                            ("lift", "High-Speed Lifts"),
                            ("rainwater", "Rainwater Harvesting"),
                            ("pet", "Pet Friendly"),
                            ("other", "Other"),
                        ],
                        default="other",
                        max_length=20,
                    ),
                ),
                ("description", models.CharField(blank=True, max_length=280)),
                ("icon", models.CharField(blank=True, help_text="Optional icon name used by the website theme.", max_length=80)),
                ("display_order", models.PositiveSmallIntegerField(default=0)),
                ("is_active", models.BooleanField(default=True)),
            ],
            options={
                "verbose_name_plural": "Amenity catalog",
                "ordering": ["display_order", "name"],
            },
        ),
        migrations.RunPython(seed_content, migrations.RunPython.noop),
    ]
