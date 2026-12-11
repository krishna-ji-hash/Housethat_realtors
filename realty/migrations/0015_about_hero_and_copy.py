from django.db import migrations, models


def fill_about_copy(apps, schema_editor):
    CompanyPage = apps.get_model("realty", "CompanyPage")
    page, _ = CompanyPage.objects.get_or_create(pk=1)
    defaults = {
        "about_hero_title": "About HouseThat",
        "about_hero_subtitle": "Building a more informed, transparent and trusted real estate ecosystem for India.",
        "mission": "Empower people with the right real estate insights.",
        "vision": "A more informed, transparent and trusted real-estate platform.",
        "values_text": "Transparency, integrity and client-first.",
        "commitment": "Better homes, stronger communities.",
        "who_we_are": (
            "HouseThat is a real estate advisory platform designed to help homebuyers, investors "
            "and businesses make confident property decisions. We combine local market knowledge, "
            "verified data and a client-centric approach to simplify the real estate journey."
        ),
        "feature_1_title": "Verified Listings",
        "feature_1_text": "Curated and verified properties",
        "feature_2_title": "Expert Guidance",
        "feature_2_text": "Professional real estate advice",
        "feature_3_title": "Market Insights",
        "feature_3_text": "Data-driven research and trends",
        "feature_4_title": "End-to-End Support",
        "feature_4_text": "From search to site visit and beyond",
    }
    changed = False
    for field, value in defaults.items():
        if not getattr(page, field):
            setattr(page, field, value)
            changed = True
    if changed:
        page.save()


def noop(apps, schema_editor):
    return None


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0014_contact_hero"),
    ]

    operations = [
        migrations.AddField(
            model_name="companypage",
            name="about_hero_image",
            field=models.ImageField(blank=True, upload_to="company/"),
        ),
        migrations.AddField(
            model_name="companypage",
            name="about_hero_title",
            field=models.CharField(blank=True, default="About HouseThat", max_length=120),
        ),
        migrations.AddField(
            model_name="companypage",
            name="about_hero_subtitle",
            field=models.CharField(
                blank=True,
                default="Building a more informed, transparent and trusted real estate ecosystem for India.",
                max_length=280,
            ),
        ),
        migrations.RunPython(fill_about_copy, noop),
    ]
