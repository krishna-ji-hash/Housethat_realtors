from django.db import migrations


def copy_legacy_redirects(apps, schema_editor):
    Legacy = apps.get_model("realty", "SEORedirect")
    SEORedirect = apps.get_model("seo", "SEORedirect")
    for row in Legacy.objects.all().iterator():
        path = (row.from_path or "").strip().rstrip("/") or "/"
        if not path.startswith("/"):
            continue
        SEORedirect.objects.update_or_create(
            from_path=path,
            defaults={
                "to_url": row.to_url,
                "is_permanent": row.is_permanent,
                "is_active": row.is_active,
                "auto_created": False,
                "note": (row.note or "Migrated from realty.SEORedirect")[:200],
            },
        )


def noop_reverse(apps, schema_editor):
    return None


class Migration(migrations.Migration):
    dependencies = [
        ("seo", "0001_initial_seo_tables"),
        ("realty", "0025_global_seo_settings"),
    ]

    operations = [
        migrations.RunPython(copy_legacy_redirects, noop_reverse),
    ]
