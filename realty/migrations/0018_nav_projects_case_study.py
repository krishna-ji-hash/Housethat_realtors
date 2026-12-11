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
    ("listing_rent", "Rent Properties · legacy"),
    ("listing_commercial", "Commercial · /properties/?category=commercial"),
    ("listing_residencies", "Residencies · /properties/?segment=residential"),
    ("listing_new", "New Launch · /properties/?possession=new"),
    ("listing_pre", "Pre Launch · /properties/?possession=pre"),
    ("listing_ready", "Ready to Move · /properties/?possession=ready"),
    ("listing_cta", "Properties pages · bottom banner"),
    ("insights_hero", "Insights · /insights/"),
    ("insights_market", "Market Updates · /insights/?category=market-updates"),
    ("insights_case", "Case Study · /insights/?category=case-study"),
    ("stories_hero", "Web Stories · /web-stories/"),
    ("builders_hero", "Builders · /builders/"),
    ("builders_cta", "Builders pages · bottom banner"),
    ("compare_hero", "Compare · /compare/"),
    ("compare_cta", "Compare · bottom banner"),
]


def seed_sections(apps, schema_editor):
    SiteSection = apps.get_model("realty", "SiteSection")
    rows = [
        ("listing_new", 205, "", "New Launch Projects in Delhi NCR", "Browse published new launches by budget, configuration and location — then talk to our team for site visits."),
        ("listing_pre", 206, "", "Pre Launch Projects in Delhi NCR", "Browse published pre-launch projects by budget, configuration and location — then talk to our team for early details."),
        ("listing_ready", 207, "", "Ready to Move Projects in Delhi NCR", "Browse published ready-to-move homes by budget, configuration and location — then talk to our team for visits."),
        ("insights_case", 222, "", "Case Studies", "Real buyer journeys, project reviews and decision notes published by the HouseThat desk."),
        ("stories_hero", 223, "", "Web Stories", "Quick insights, market updates and property highlights in a visually engaging format."),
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
        if row.display_order != order:
            row.display_order = order
            changed = True
        if changed:
            row.save()


def noop(apps, schema_editor):
    return None


class Migration(migrations.Migration):

    dependencies = [
        ("realty", "0017_nav_page_sections"),
    ]

    operations = [
        migrations.AlterField(
            model_name="project",
            name="status",
            field=models.CharField(
                choices=[
                    ("ready", "Ready to Move"),
                    ("construction", "Under Construction"),
                    ("new", "New Launch"),
                    ("pre", "Pre Launch"),
                ],
                default="construction",
                max_length=15,
                verbose_name="Construction status",
            ),
        ),
        migrations.AlterField(
            model_name="sitesection",
            name="key",
            field=models.SlugField(choices=KEYS, max_length=40, unique=True),
        ),
        migrations.RunPython(seed_sections, noop),
    ]
