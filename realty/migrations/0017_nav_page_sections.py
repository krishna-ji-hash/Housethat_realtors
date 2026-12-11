from django.db import migrations, models


KEYS = [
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
    ("listing_hero", "Projects · /properties/"),
    ("listing_buy", "Buy Properties · /properties/?category=buy"),
    ("listing_rent", "Rent Properties · /properties/?category=rent"),
    ("listing_commercial", "Commercial · /properties/?category=commercial"),
    ("listing_residencies", "Residencies · /properties/?segment=residential"),
    ("listing_cta", "Properties pages · bottom banner"),
    ("insights_hero", "Insights · /insights/"),
    ("insights_market", "Market Updates · /insights/?category=market-updates"),
    ("stories_hero", "Web Stories · /web-stories/"),
    ("builders_hero", "Builders · /builders/"),
    ("builders_cta", "Builders pages · bottom banner"),
    ("compare_hero", "Compare · /compare/"),
    ("compare_cta", "Compare · bottom banner"),
]


def seed_nav_sections(apps, schema_editor):
    SiteSection = apps.get_model("realty", "SiteSection")
    rows = [
        ("listing_hero", 200, "", "Residential Properties in Delhi NCR", "Compare published projects by budget, configuration, builder and possession — then talk to our team for pricing details and site visits."),
        ("listing_buy", 201, "", "Residential Properties in Delhi NCR", "Compare published projects by budget, configuration, builder and possession — then talk to our team for pricing details and site visits."),
        ("listing_rent", 202, "", "Rental Properties in Delhi NCR", "Compare published rental listings by budget, configuration and location — then talk to our team for pricing details and visits."),
        ("listing_commercial", 203, "", "Commercial Properties in Delhi NCR", "Compare published commercial listings by budget, type and location — then talk to our team for pricing details."),
        ("listing_residencies", 204, "", "Residential Properties in Delhi NCR", "Compare published residencies by budget, configuration, builder and possession — then talk to our team for site visits."),
        ("listing_cta", 210, "", "Need Help Finding the Right Property?", "Connect with our experts for personalized recommendations, pricing details, and site visits."),
        ("insights_hero", 220, "", "Real Estate Insights for a Smarter Tomorrow", "Expert guides, market updates, investment tips and local insights to help you make informed real estate decisions."),
        ("insights_market", 221, "", "Market Updates", "Latest market notes, pricing context and local movement — published by the HouseThat desk."),
        ("stories_hero", 222, "", "Web Stories", "Quick insights, market updates and property highlights in a visually engaging format."),
        ("builders_hero", 230, "", "India’s Most Trusted Real Estate Builders", "Explore published developers in Noida, Greater Noida, Delhi NCR and across India. Open a profile for their live projects."),
        ("builders_cta", 240, "Expert consultation", "Looking for the Right Builder?", "Our experts will help you compare builders and projects and find an option that fits what you need."),
        ("compare_hero", 250, "", "Compare Properties", "Make a confident decision. Compare price, configuration, amenities, location and more side by side."),
        ("compare_cta", 260, "", "Need Help Choosing the Right Property?", "Our experts will help you compare properties, understand pricing and schedule site visits."),
    ]
    for key, order, eyebrow, title, body in rows:
        row, created = SiteSection.objects.get_or_create(
            key=key,
            defaults={"display_order": order, "eyebrow": eyebrow, "title": title, "body": body},
        )
        if created:
            continue
        changed = False
        if not row.title and title:
            row.title = title
            changed = True
        if not row.body and body:
            row.body = body
            changed = True
        if not row.eyebrow and eyebrow:
            row.eyebrow = eyebrow
            changed = True
        if row.display_order != order:
            row.display_order = order
            changed = True
        if changed:
            row.save()


def noop(apps, schema_editor):
    return None


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0016_site_sections"),
    ]

    operations = [
        migrations.AlterField(
            model_name="sitesection",
            name="key",
            field=models.SlugField(choices=KEYS, max_length=40, unique=True),
        ),
        migrations.RunPython(seed_nav_sections, noop),
    ]
