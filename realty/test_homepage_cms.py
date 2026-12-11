"""Homepage Website pages marketing CMS wiring."""

from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings
from django.urls import reverse

from crm.roles import CONTENT_EDITOR, ensure_roles
from crm.tests import make_user

from .models import CompanyPage, SiteSection, SiteSetting


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class HomepageMarketingCmsAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        SiteSection.ensure_defaults()
        cls.editor = make_user("webcms", CONTENT_EDITOR)
        perm = Permission.objects.get(codename="change_sitesetting")
        cls.editor.user_permissions.add(perm)

    def test_why_part_includes_company_feature_fields(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse("crm:website_content") + "?page=home&part=why")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Four Why feature cards", html)
        self.assertIn("company-feature_1_title", html)
        self.assertIn("Why Choose HouseThat", html)

    def test_why_part_saves_feature_card(self):
        self.client.force_login(self.editor)
        company = CompanyPage.load()
        section = SiteSection.objects.get(key="home_why")
        url = reverse("crm:website_content") + "?page=home&part=why"
        # Build formset management + company fields
        payload = {
            "_page": "home",
            "_part": "why",
            "sections-TOTAL_FORMS": "1",
            "sections-INITIAL_FORMS": "1",
            "sections-MIN_NUM_FORMS": "0",
            "sections-MAX_NUM_FORMS": "1000",
            "sections-0-id": str(section.pk),
            "sections-0-eyebrow": section.eyebrow,
            "sections-0-title": "Why CMS Heading",
            "sections-0-body": section.body,
            "sections-0-link_label": "",
            "sections-0-is_enabled": "on",
            "sections-0-display_order": str(section.display_order),
            "company-feature_1_title": "CMS Feature One",
            "company-feature_1_text": "CMS feature one body",
            "company-feature_2_title": company.feature_2_title,
            "company-feature_2_text": company.feature_2_text,
            "company-feature_3_title": company.feature_3_title,
            "company-feature_3_text": company.feature_3_text,
            "company-feature_4_title": company.feature_4_title,
            "company-feature_4_text": company.feature_4_text,
        }
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, 302)
        company.refresh_from_db()
        section.refresh_from_db()
        self.assertEqual(company.feature_1_title, "CMS Feature One")
        self.assertEqual(section.title, "Why CMS Heading")

    def test_all_projects_part_exists(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse("crm:website_content") + "?page=home&part=all-projects")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "All Projects")

    def test_brand_part_includes_footer_blurb(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse("crm:website_content") + "?page=home&part=brand")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "footer_blurb")
        self.assertContains(response, "Footer intro")

    def test_search_part_and_homepage_render(self):
        self.client.force_login(self.editor)
        admin = self.client.get(reverse("crm:website_content") + "?page=home&part=search")
        self.assertEqual(admin.status_code, 200)
        self.assertContains(admin, "search_tabs")
        self.assertContains(admin, "Popular search")

        settings_row = SiteSetting.load()
        settings_row.search_tabs = "buy|Buy Homes\nnew|Fresh Launch"
        settings_row.search_button_label = "Find now"
        settings_row.search_popular_label = "Hot areas"
        settings_row.search_popular_links = "CMS City|location=CMS City"
        settings_row.save()

        html = self.client.get(reverse("home")).content.decode()
        self.assertIn("Buy Homes", html)
        self.assertIn("Fresh Launch", html)
        self.assertIn("Find now", html)
        self.assertIn("Hot areas", html)
        self.assertIn("CMS City", html)
        self.assertIn("location=CMS City", html)

    def test_website_picker_search_indexes_live_content(self):
        from crm.website_menu import page_by_slug, part_by_slug, picker_context, part_search_text

        settings_row = SiteSetting.load()
        settings_row.hero_title = "UniqueHeroCMSTitle99"
        settings_row.save(update_fields=["hero_title"])
        SiteSection.objects.filter(key="home_featured").update(title="UniqueFeaturedCMSTitle88")

        home = page_by_slug("home")
        hero = part_by_slug(home, "hero")
        featured = part_by_slug(home, "featured")
        self.assertIn("uniqueherocmstitle99", part_search_text(hero))
        self.assertIn("uniquefeaturedcmstitle88", part_search_text(featured))

        self.client.force_login(self.editor)
        response = self.client.get(reverse("crm:website_content") + "?page=home&part=featured")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "data-picker-search")
        self.assertContains(response, "UniqueFeaturedCMSTitle88")
        ctx = picker_context(home, featured)
        featured_part = next(item for item in ctx["parts"] if item["slug"] == "featured")
        self.assertIn("uniquefeaturedcmstitle88", featured_part["search_text"])
