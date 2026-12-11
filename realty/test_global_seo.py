from django.urls import reverse

from crm.roles import ensure_roles
from crm.tests import make_user
from realty.models import SiteSetting

from django.test import TestCase


class GlobalSEOSettingsTests(TestCase):
    def setUp(self):
        ensure_roles()
        self.admin = make_user("seoglobal", superuser=True)
        self.site = SiteSetting.load()

    def test_global_seo_page_saves_and_feeds_public_defaults(self):
        self.client.force_login(self.admin)
        session = self.client.session
        session["crm_mfa_verified"] = True
        session.save()

        url = reverse("crm:global_seo_settings")
        html = self.client.get(url).content.decode()
        for label in (
            "Website Information",
            "Brand images (upload)",
            "Social Profiles",
            "Technical Settings",
            "Schema Settings",
            "Website Name",
            "Website Logo",
            "Default OG / social share image",
            "Default robots meta",
            "AI Crawler Rules",
            "Global Entity ID",
        ):
            self.assertIn(label, html)

        response = self.client.post(url, {
            "website_name": "HouseThat Homes",
            "website_url": "https://housethat.in",
            "website_language": "en-IN",
            "website_description": "Homes across Delhi NCR.",
            "business_name": "HouseThat Realtors",
            "business_type": "RealEstateAgent",
            "email": "hello@housethat.in",
            "phone": "+91 99999 11111",
            "facebook_url": "https://facebook.com/housethat",
            "instagram_url": "",
            "linkedin_url": "",
            "youtube_url": "",
            "x_url": "",
            "pinterest_url": "https://pinterest.com/housethat",
            "default_canonical_base": "https://housethat.in",
            "default_robots": "index, follow",
            "default_meta_description_template": "{page} | {business}",
            "sitemap_enabled": "on",
            "robots_extra": "Crawl-delay: 5",
            "ai_crawler_rules": "User-agent: GPTBot\nAllow: /",
            "https_enforcement": "on",
            "trailing_slash": "on",
            "organization_schema_enabled": "on",
            "website_schema_enabled": "on",
            "global_entity_id": "#housethat-org",
            "schema_logo_url": "",
            "address": "Noida, UP",
            "schema_default_language": "en-IN",
            "llms_extra": "",
        })
        self.assertEqual(response.status_code, 302, response.content.decode()[:400])
        self.site.refresh_from_db()
        self.assertEqual(self.site.website_name, "HouseThat Homes")
        self.assertEqual(self.site.pinterest_url, "https://pinterest.com/housethat")
        self.assertEqual(self.site.resolved_entity_id(), "https://housethat.in/#housethat-org")
        self.assertIn("HouseThat Realtors", self.site.render_meta_description(page="Home"))

        home = self.client.get(reverse("home"))
        body = home.content.decode()
        self.assertIn("HouseThat Homes", body)
        self.assertIn("#housethat-org", body)
        self.assertIn("Pinterest", str(self.site.social_links))

        robots = self.client.get(reverse("robots")).content.decode()
        self.assertIn("Crawl-delay: 5", robots)
        self.assertIn("GPTBot", robots)
        self.assertIn("Sitemap:", robots)

    def test_sitemap_can_be_disabled(self):
        self.site.sitemap_enabled = False
        self.site.save(update_fields=["sitemap_enabled"])
        self.assertEqual(self.client.get(reverse("sitemap")).status_code, 404)
        robots = self.client.get(reverse("robots")).content.decode()
        self.assertNotIn("Sitemap:", robots)
