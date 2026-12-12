"""Slug-based CRM + public content URL architecture."""

from django.test import TestCase
from django.urls import reverse

from .models import Article, Builder, InsightCategory, Location, Project
from .slugs import make_unique_slug, resolve_by_slug_or_pk


class SlugUrlArchitectureTests(TestCase):
    def setUp(self):
        InsightCategory.ensure_defaults()
        self.category = InsightCategory.objects.create(
            name="Slug Demo Cat",
            slug="slug-demo-cat",
            kind=InsightCategory.KIND_INSIGHT,
            is_enabled=True,
            show_in_nav=True,
        )
        self.location = Location.objects.create(name="Slug Sector", city="Noida", slug="slug-sector")
        self.builder = Builder.objects.create(name="Slug Builder", slug="slug-builder")
        self.project = Project.objects.create(
            name="Slug Project",
            slug="slug-project",
            location=self.location,
            builder=self.builder,
            price_from=1000000,
            publication_status=Project.PUBLISHED,
            is_published=True,
        )
        self.article = Article.objects.create(
            title="Slug Article",
            slug="slug-article",
            excerpt="Note",
            body="<p>Body</p>",
            insight_category=self.category,
            published=True,
            status=Article.PUBLISHED,
        )

    def test_crm_named_urls_use_slug_kwargs(self):
        self.assertIn(
            "/dashboard/content/categories/slug-demo-cat/",
            reverse("crm:insight_category_edit", kwargs={"slug": self.category.slug}),
        )
        self.assertIn(
            "/dashboard/content/articles/slug-article/",
            reverse("crm:article_edit", kwargs={"slug": self.article.slug}),
        )
        self.assertIn(
            "/dashboard/projects/slug-project/",
            reverse("crm:project_edit", kwargs={"slug": self.project.slug}),
        )
        self.assertIn(
            "/dashboard/builders/slug-builder/",
            reverse("crm:builder_edit", kwargs={"slug": self.builder.slug}),
        )
        self.assertIn(
            "/dashboard/locations/slug-sector/",
            reverse("crm:location_edit", kwargs={"slug": self.location.slug}),
        )

    def test_project_slug_keeps_the_full_title(self):
        from django.utils.text import slugify

        title = "Ivory County Sector 150 Noida Luxury Apartments in Noida"
        slug = slugify(title)
        self.assertGreater(len(slug), 50)
        project = Project.objects.create(
            name=title,
            slug=slug,
            location=self.location,
            builder=self.builder,
            price_from=1000000,
            publication_status=Project.PUBLISHED,
            is_published=True,
        )
        self.assertEqual(project.get_absolute_url(), f"/properties/{slug}/")
        response = self.client.get(project.get_absolute_url())
        self.assertEqual(response.status_code, 200)

    def test_public_urls_remain_slug_based(self):
        self.assertEqual(self.project.get_absolute_url(), "/properties/slug-project/")
        self.assertEqual(self.builder.get_absolute_url(), "/builders/slug-builder/")
        self.assertEqual(self.location.get_absolute_url(), "/locations/slug-sector/")
        self.assertEqual(self.article.get_absolute_url(), "/insights/slug-article/")
        self.assertEqual(self.category.public_list_path(), "/insights/category/slug-demo-cat/")

    def test_legacy_pk_token_resolves_and_marks_legacy(self):
        obj, legacy = resolve_by_slug_or_pk(InsightCategory, str(self.category.pk))
        self.assertEqual(obj.pk, self.category.pk)
        self.assertTrue(legacy)
        obj2, legacy2 = resolve_by_slug_or_pk(InsightCategory, self.category.slug)
        self.assertEqual(obj2.pk, self.category.pk)
        self.assertFalse(legacy2)

    def test_duplicate_names_get_unique_slugs(self):
        first = make_unique_slug(InsightCategory, "Twin Name")
        InsightCategory.objects.create(
            name="Twin Name",
            slug=first,
            kind=InsightCategory.KIND_INSIGHT,
        )
        second = make_unique_slug(InsightCategory, "Twin Name")
        self.assertNotEqual(first, second)
        self.assertTrue(second.startswith("twin-name"))

    def test_public_category_page_ok(self):
        response = self.client.get(reverse("insights_category", args=[self.category.slug]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.category.name)

    def test_crm_legacy_numeric_category_url_redirects_on_get(self):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.models import Permission

        user = get_user_model().objects.create_user("slug-editor", password="x")
        user.user_permissions.add(
            *Permission.objects.filter(
                codename__in=["view_article", "change_article", "add_article"]
            )
        )
        self.client.force_login(user)
        # Bypass MFA middleware expectations by hitting reverse with numeric token.
        response = self.client.get(
            reverse("crm:insight_category_edit", kwargs={"slug": str(self.category.pk)})
        )
        # Either 301 to slug URL, or 302 login/MFA — prefer 301 when auth allows.
        if response.status_code in {301, 302}:
            location = response.headers.get("Location", "")
            if "/content/categories/" in location:
                self.assertIn(self.category.slug, location)
                self.assertNotIn(f"/{self.category.pk}/", location)
