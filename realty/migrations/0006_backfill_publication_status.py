from django.db import migrations
from django.db.models import F


def backfill(apps, schema_editor):
    Project = apps.get_model("realty", "Project")
    Lead = apps.get_model("realty", "Lead")
    Project.objects.filter(archived_at__isnull=False).update(publication_status="archived")
    Project.objects.filter(archived_at__isnull=True, is_published=True).update(publication_status="published")
    Project.objects.filter(archived_at__isnull=True, is_published=False).update(publication_status="draft")
    Lead.objects.filter(last_activity_at__isnull=True).update(last_activity_at=F("updated_at"))


class Migration(migrations.Migration):
    dependencies = [
        ("realty", "0005_alter_project_options_lead_interested_configuration_and_more"),
    ]

    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
