from django.contrib.contenttypes.models import ContentType
from django.test import Client, TestCase
from realty.models import Builder, Location, Project

from .models import SEOAuditLog, SEOContent, SEOMeta, SEORedirect
from .services import content_id_for, ensure_content, sync_meta_from_project


class SEOStorageTests(TestCase):
    def setUp(self):
        self.builder = Builder.objects.create(name="SEO Builder", slug="seo-builder")
        self.location = Location.objects.create(name="Sector 1", city="Noida", slug="sector-1")
        self.project = Project.objects.create(
            name="SEO Towers",
            slug="seo-towers",
            builder=self.builder,
            location=self.location,
            price_from=1000000,
            seo_title="SEO Towers Meta",
            seo_description="Project meta description for SEO storage tests.",
            publication_status=Project.PUBLISHED,
            is_published=True,
        )

    def test_content_id_links_meta_tables(self):
        content = ensure_content(self.project)
        self.assertTrue(content.content_id)
        self.assertEqual(content_id_for(self.project), str(content.content_id))
        meta = SEOMeta.objects.get(content=content)
        sync_meta_from_project(self.project)
        meta.refresh_from_db()
        self.assertEqual(meta.seo_title, "SEO Towers Meta")
        self.assertEqual(
            SEOContent.objects.filter(
                content_type=ContentType.objects.get_for_model(Project),
                object_id=self.project.pk,
            ).count(),
            1,
        )

    def test_slug_change_creates_301_when_enabled(self):
        content = ensure_content(self.project)
        old_path = content.path
        self.assertTrue(old_path)
        self.project.slug = "seo-towers-renamed"
        self.project.save()
        content.refresh_from_db()
        self.assertNotEqual(content.path, old_path)
        redirect = SEORedirect.objects.get(from_path=old_path.rstrip("/") or "/")
        self.assertEqual(redirect.to_url, content.path)
        self.assertTrue(redirect.is_permanent)
        self.assertTrue(redirect.auto_created)
        self.assertTrue(SEOAuditLog.objects.filter(action="redirect_auto").exists())

    def test_slug_change_skips_redirect_when_disabled(self):
        content = ensure_content(self.project, auto_redirect_on_slug_change=False)
        old_path = content.path
        self.project.slug = "seo-towers-manual"
        self.project.save()
        self.assertFalse(SEORedirect.objects.filter(from_path=old_path.rstrip("/") or "/").exists())

    def test_middleware_applies_seo_redirect(self):
        ensure_content(self.project)
        old = self.project.get_absolute_url()
        self.project.slug = "seo-towers-live"
        self.project.save()
        client = Client()
        response = client.get(old.rstrip("/") or "/")
        self.assertIn(response.status_code, (301, 302))
        self.assertEqual(response.url.rstrip("/"), self.project.get_absolute_url().rstrip("/"))
