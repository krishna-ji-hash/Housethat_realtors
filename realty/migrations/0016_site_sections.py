from django.db import migrations, models


def seed_sections(apps, schema_editor):
    SiteSection = apps.get_model("realty", "SiteSection")
    defs = [
        ("home_trust_1", 5, "", "RERA-aware listings", "Registration numbers shown when recorded"),
        ("home_trust_2", 6, "", "Documented verification", "A checked date appears only after review"),
        ("home_trust_3", 7, "", "Local market expertise", "Noida, Greater Noida, Gurgaon and YEIDA"),
        ("home_trust_4", 8, "", "End-to-end guidance", "From shortlist to scheduled site visit"),
        ("home_featured", 10, "The edited collection", "Featured Projects", "Projects published in our catalog — not invented inventory."),
        ("home_locations", 20, "Where life happens", "Explore by Location", "Start with the NCR corridors we actively cover."),
        ("home_why", 30, "Our difference", "Why Choose HouseThat", "Neighborhood insight, clear project information and personal support — without unverified claims."),
        ("home_brief", 40, "Build your brief", "Shortlist, Rank and Set a Budget", "Swipe to shortlist, drag to rank what matters, then slide to your budget."),
        ("home_tools", 50, "Nearby essentials", "Connectivity and Maps", "Metro, schools, hospitals and highways are listed only when recorded for a location."),
        ("home_launches", 60, "Just released", "New Launches and New Opportunities", "Only projects marked as a new launch in the catalog."),
        ("home_catalog", 70, "Keep exploring", "Browse the Catalog", "Published projects stream in here as you scroll."),
        ("home_metrics", 80, "Real guidance. Real people.", "HouseThat, in numbers we stand behind", ""),
        ("home_testimonials", 90, "Client voices", "What Our Clients Are Saying", "Only reviews approved in Admin are published."),
        ("home_insights", 100, "Know before you move", "Insights, Guides and Stories", "Market notes, sector guides and web stories published by the team."),
        ("home_cta", 110, "Your next chapter starts here", "Let's Find Your Perfect Home", "Share your requirements or book a site visit. Your details stay private with our team."),
        ("listing_hero", 200, "", "", ""),
        ("listing_cta", 210, "", "", ""),
        ("insights_hero", 220, "", "", ""),
        ("builders_hero", 230, "", "", ""),
        ("builders_cta", 240, "", "", ""),
        ("compare_hero", 250, "", "", ""),
        ("compare_cta", 260, "", "", ""),
    ]
    for key, order, eyebrow, title, body in defs:
        SiteSection.objects.get_or_create(
            key=key,
            defaults={"display_order": order, "eyebrow": eyebrow, "title": title, "body": body},
        )


def noop(apps, schema_editor):
    return None


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0015_about_hero_and_copy"),
    ]

    operations = [
        migrations.AddField(
            model_name="companypage",
            name="feature_1_image",
            field=models.ImageField(blank=True, upload_to="company/features/"),
        ),
        migrations.AddField(
            model_name="companypage",
            name="feature_2_image",
            field=models.ImageField(blank=True, upload_to="company/features/"),
        ),
        migrations.AddField(
            model_name="companypage",
            name="feature_3_image",
            field=models.ImageField(blank=True, upload_to="company/features/"),
        ),
        migrations.AddField(
            model_name="companypage",
            name="feature_4_image",
            field=models.ImageField(blank=True, upload_to="company/features/"),
        ),
        migrations.CreateModel(
            name="SiteSection",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "key",
                    models.SlugField(
                        choices=[
                            ("home_trust_1", "Home · Trust 1"),
                            ("home_trust_2", "Home · Trust 2"),
                            ("home_trust_3", "Home · Trust 3"),
                            ("home_trust_4", "Home · Trust 4"),
                            ("home_featured", "Home · Featured projects"),
                            ("home_locations", "Home · Locations"),
                            ("home_why", "Home · Why HouseThat"),
                            ("home_brief", "Home · Brief tools"),
                            ("home_tools", "Home · Map and tools"),
                            ("home_launches", "Home · New launches"),
                            ("home_catalog", "Home · Catalog"),
                            ("home_metrics", "Home · Numbers"),
                            ("home_testimonials", "Home · Reviews"),
                            ("home_insights", "Home · Insights"),
                            ("home_cta", "Home · Visit CTA"),
                            ("listing_hero", "Listing · Hero image"),
                            ("listing_cta", "Listing · Bottom banner"),
                            ("insights_hero", "Insights · Hero image"),
                            ("builders_hero", "Builders · Hero image"),
                            ("builders_cta", "Builders · Bottom banner"),
                            ("compare_hero", "Compare · Hero image"),
                            ("compare_cta", "Compare · Bottom banner"),
                        ],
                        max_length=40,
                        unique=True,
                    ),
                ),
                ("eyebrow", models.CharField(blank=True, max_length=120)),
                ("title", models.CharField(blank=True, max_length=160)),
                ("body", models.CharField(blank=True, max_length=320)),
                ("image", models.ImageField(blank=True, upload_to="sections/")),
                ("display_order", models.PositiveSmallIntegerField(default=0)),
            ],
            options={
                "ordering": ["display_order", "key"],
                "verbose_name": "Site section",
            },
        ),
        migrations.RunPython(seed_sections, noop),
    ]
