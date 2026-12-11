"""Focused coverage for page-specific marketing CMS wiring."""

from django.test import TestCase
from django.urls import reverse

from crm.website_menu import page_by_slug, page_search_text, part_search_text, picker_context

from .models import (
    CompanyMilestone,
    CompanyPage,
    ContactFAQ,
    ListingPageChrome,
    SiteSection,
    SiteSetting,
    TeamMember,
)


class AllPagesMarketingCmsTests(TestCase):
    def setUp(self):
        SiteSection.ensure_defaults()
        ListingPageChrome.ensure_defaults()
        self.settings = SiteSetting.load()
        self.company = CompanyPage.load()

    def test_listing_filter_chrome_is_page_specific(self):
        buy = ListingPageChrome.load("listing_buy")
        commercial = ListingPageChrome.load("listing_commercial")
        buy.search_button_label = "Buy Find Homes"
        buy.filters_title = "Buy Filters Drawer"
        buy.filter_groups = "bhk|Buy BHK Group|1\ntransaction|Hidden Buy Tx|0\ncity|Buy City Group|1"
        buy.sort_label = "Buy Sort"
        buy.save()
        commercial.search_button_label = "Commercial Search"
        commercial.filters_title = "Commercial Filters"
        commercial.save()
        SiteSection.objects.filter(key="listing_buy_cta").update(
            title="Buy CTA Title",
            link_label="Buy Talk Expert",
        )
        SiteSection.objects.filter(key="listing_commercial_cta").update(
            link_label="Commercial Talk Expert",
        )

        buy_html = self.client.get(reverse("listing") + "?category=buy").content.decode()
        self.assertIn("Buy Find Homes", buy_html)
        self.assertIn("Buy Filters Drawer", buy_html)
        self.assertIn("Buy BHK Group", buy_html)
        self.assertIn("Buy City Group", buy_html)
        self.assertNotIn("Hidden Buy Tx", buy_html)
        self.assertIn("Buy Sort", buy_html)
        self.assertIn("Buy Talk Expert", buy_html)
        self.assertNotIn("Commercial Search", buy_html)

        commercial_html = self.client.get(reverse("listing") + "?category=commercial").content.decode()
        self.assertIn("Commercial Search", commercial_html)
        self.assertIn("Commercial Filters", commercial_html)
        self.assertIn("Commercial Talk Expert", commercial_html)
        self.assertNotIn("Buy Find Homes", commercial_html)
        self.assertNotIn("Buy Talk Expert", commercial_html)

    def test_insights_bands_are_page_specific(self):
        SiteSection.objects.filter(key="insights_latest").update(title="Main Latest Insights")
        SiteSection.objects.filter(key="insights_newsletter").update(title="Main Newsletter")
        SiteSection.objects.filter(key="insights_market_latest").update(title="Market Latest Only")
        SiteSection.objects.filter(key="insights_market_newsletter").update(title="Market Newsletter Only")

        main = self.client.get(reverse("insights")).content.decode()
        self.assertIn("Main Latest Insights", main)
        self.assertIn("Main Newsletter", main)
        self.assertNotIn("Market Latest Only", main)

        market = self.client.get(reverse("insights"), {"category": "market-updates"}).content.decode()
        self.assertIn("Market Latest Only", market)
        self.assertIn("Market Newsletter Only", market)
        self.assertNotIn("Main Latest Insights", market)

    def test_compare_and_builders_chrome(self):
        SiteSection.objects.filter(key="compare_points").update(body="Alpha|One\nBeta|Two")
        SiteSection.objects.filter(key="compare_picker").update(
            title="CMS Add Properties",
            body="CMS picker intro copy.",
        )
        SiteSection.objects.filter(key="compare_highlights").update(
            title="CMS Key Highlights",
            body="Price|CMS price note",
        )
        SiteSection.objects.filter(key="compare_advice").update(
            title="CMS Still deciding?",
            link_label="CMS Get Advice",
        )
        SiteSection.objects.filter(key="compare_cta").update(link_label="CMS Compare Expert")
        SiteSection.objects.filter(key="builders_directory").update(
            title="CMS All Builders",
            body="CMS directory lead.",
        )
        SiteSection.objects.filter(key="builders_cta").update(link_label="CMS Builder Expert")

        compare = self.client.get(reverse("compare")).content.decode()
        self.assertIn("Alpha", compare)
        self.assertIn("CMS Add Properties", compare)
        self.assertIn("CMS picker intro copy.", compare)
        self.assertIn("CMS Key Highlights", compare)
        self.assertIn("CMS price note", compare)
        self.assertIn("CMS Still deciding?", compare)
        self.assertIn("CMS Get Advice", compare)
        self.assertIn("CMS Compare Expert", compare)

        builders = self.client.get(reverse("builders")).content.decode()
        self.assertIn("CMS All Builders", builders)
        self.assertIn("CMS directory lead.", builders)
        self.assertIn("CMS Builder Expert", builders)

    def test_about_contact_legal_chrome(self):
        self.company.who_heading = "CMS Who We Are"
        self.company.journey_heading = "CMS Our Journey"
        self.company.team_heading = "CMS Leadership"
        self.company.contact_call_title = "CMS Call Us"
        self.company.contact_form_title = "CMS Send Message"
        self.company.contact_faq_title = "CMS FAQ Title"
        self.company.contact_faq_lead = "CMS FAQ lead copy."
        self.company.contact_map_title = "CMS Office Map"
        self.company.contact_map_link_label = "CMS Open Maps"
        self.company.terms_hero_title = "CMS Terms Hero"
        self.company.privacy_hero_title = "CMS Privacy Hero"
        self.company.save()
        CompanyMilestone.objects.create(
            page=self.company, year=2022, title="CMS Milestone", is_published=True
        )
        TeamMember.objects.create(
            page=self.company, name="CMS Leader", role="Advisor", is_published=True
        )
        ContactFAQ.objects.create(
            page=self.company,
            question="CMS sample question?",
            answer="CMS sample answer.",
            is_published=True,
        )
        self.settings.metric_label_years = "CMS Years On About"
        self.settings.years_experience = 12
        self.settings.address = "Sector 62, Noida"
        self.settings.save()

        about = self.client.get(reverse("about_us")).content.decode()
        self.assertIn("CMS Who We Are", about)
        self.assertIn("CMS Our Journey", about)
        self.assertIn("CMS Leadership", about)
        self.assertIn("CMS Years On About", about)

        contact = self.client.get(reverse("contact_us")).content.decode()
        self.assertIn("CMS Call Us", contact)
        self.assertIn("CMS Send Message", contact)
        self.assertIn("CMS FAQ Title", contact)
        self.assertIn("CMS FAQ lead copy.", contact)
        self.assertIn("CMS Office Map", contact)
        self.assertIn("CMS Open Maps", contact)

        self.assertContains(self.client.get(reverse("terms_and_conditions")), "CMS Terms Hero")
        self.assertContains(self.client.get(reverse("privacy_policy")), "CMS Privacy Hero")

    def test_picker_page_search_surfaces_families(self):
        SiteSection.objects.filter(key="insights_newsletter").update(
            title="Stay Ahead with Real Estate Insights"
        )
        self.settings.metric_label_families = "Families guided"
        self.settings.families_guided = 2400
        self.settings.save()

        insights_blob = page_search_text(page_by_slug("insights"))
        self.assertIn("newsletter", insights_blob)
        self.assertIn("stay ahead with real estate insights", insights_blob)

        about_blob = page_search_text(page_by_slug("about"))
        self.assertIn("families guided", about_blob)
        self.assertIn("2400", about_blob)

        buy_filters = next(p for p in page_by_slug("buy")["parts"] if p["slug"] == "filters")
        filters_blob = part_search_text(buy_filters)
        self.assertIn("filter_groups", filters_blob)
        self.assertIn("listing_buy", filters_blob)

    def test_website_pages_picker_renders_search_blobs(self):
        page = page_by_slug("buy")
        part = next(item for item in page["parts"] if item["slug"] == "filters")
        helper = picker_context(page, part)
        page_option = next(item for item in helper["groups"][0]["pages"] if item["slug"] == "buy")
        self.assertIn("listing_buy", page_option["search_text"])
        filters_part = next(item for item in helper["parts"] if "filter_groups" in item["search_text"])
        self.assertTrue(filters_part["search_text"])
        self.assertEqual(helper["page_slug"], "buy")
