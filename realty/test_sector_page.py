from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Builder, Lead, Location, LocationAmenity, LocationFAQ, PriceTrend, Project


class SectorPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.location = Location.objects.create(
            name="Sector 150", city="Noida", slug="sector-150",
            summary="A recorded residential sector.",
            about="Wide roads are recorded for this sector.",
            highlights="Green and well planned\nWide roads",
            reasons="Along the Noida-Greater Noida Expressway\nPublished residential projects",
            eyebrow="Recorded sector",
        )
        cls.neighbour = Location.objects.create(name="Sector 151", city="Noida", slug="sector-151")
        cls.builder = Builder.objects.create(name="Northwind Group", slug="northwind")
        cls.project = Project.objects.create(
            name="River Court", slug="river-court", builder=cls.builder, location=cls.location,
            price_from=Decimal("15500000"), bhk="3 BHK", property_type="apartment",
            status="new", featured=True, description="Recorded homes.",
        )
        cls.ready = Project.objects.create(
            name="Ready Court", slug="ready-court", builder=cls.builder, location=cls.location,
            price_from=Decimal("9000000"), bhk="2 BHK", status="ready", description="Ready homes.",
        )
        Project.objects.create(
            name="Draft Court", slug="draft-court", builder=cls.builder, location=cls.location,
            price_from=Decimal("1"), is_published=False, description="Hidden.",
        )
        LocationAmenity.objects.create(location=cls.location, category="metro", name="Sector 148 Metro", distance_note="")
        LocationAmenity.objects.create(location=cls.location, category="school", name="Recorded School")
        LocationFAQ.objects.create(location=cls.location, question="What is published here?", answer="Only saved answers.")
        LocationFAQ.objects.create(location=cls.location, question="Hidden question?", answer="Not public.", is_published=False)
        PriceTrend.objects.create(
            location=cls.location, period_label="Q1", year=2024, price_per_sqft=Decimal("8000"),
            change_percent=Decimal("28"), source_note="", is_published=True,
        )

    def page(self, slug="sector-150"):
        return self.client.get(reverse("sector_page", kwargs={"slug": slug}))

    def test_published_records_render_without_invented_figures(self):
        response = self.page()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sector 150")
        self.assertContains(response, "River Court")
        self.assertContains(response, "Ready Court")
        self.assertContains(response, "Featured")
        self.assertContains(response, "Sector 148 Metro")
        self.assertContains(response, "What is published here?")
        self.assertContains(response, "Sector 151")
        self.assertContains(response, reverse("listing"))
        self.assertContains(response, f'name="sector"')
        self.assertContains(response, f'value="{self.location.pk}"')
        self.assertNotContains(response, "Draft Court")
        self.assertNotContains(response, "Hidden question?")
        self.assertNotContains(response, "2 mins")
        self.assertNotContains(response, "ACE Arte")
        self.assertNotContains(response, "Frenomily")
        self.assertNotContains(response, "Happy Families")
        self.assertNotContains(response, "8,800")
        self.assertNotContains(response, "Price Trends in Sector 150")
        self.assertContains(response, reverse("project_detail", kwargs={"slug": "river-court"}))
        self.assertContains(response, "Properties in Sector 150")

    def test_chart_uses_only_sourced_prices(self):
        PriceTrend.objects.create(
            location=self.location, period_label="2024", year=2024, price_per_sqft=Decimal("8100"),
            change_percent=Decimal("2"), source_note="Desk record", is_published=True,
        )
        alone = self.page()
        self.assertContains(alone, "One sourced rate")
        self.assertContains(alone, "8100")
        self.assertNotContains(alone, "28%")
        PriceTrend.objects.create(
            location=self.location, period_label="2025", year=2025, price_per_sqft=Decimal("8400"),
            change_percent=Decimal("4"), source_note="Desk record", is_published=True,
        )
        response = self.page()
        self.assertContains(response, "<polyline")
        self.assertContains(response, "8,400")
        self.assertContains(response, "Desk record")
        self.assertNotContains(response, "8,000")

    def test_missing_sector_is_not_found(self):
        self.assertEqual(self.page("missing-sector").status_code, 404)

    def test_new_launches_skip_ready_projects(self):
        response = self.page()
        launch = response.content.split(b"Upcoming")[1].split(b"Need Help Finding")[0]
        self.assertIn(b"River Court", launch)
        self.assertNotIn(b"Ready Court", launch)

    def test_enquiry_reaches_the_existing_desk(self):
        response = self.client.post(reverse("inquiry"), {
            "name": "Anika Shah",
            "phone": "9876501234",
            "consent": "on",
            "project": self.project.pk,
            "interest": "Sector 150",
            "intent": "callback",
            "source": "Sector page",
            "next": reverse("sector_page", kwargs={"slug": "sector-150"}),
        })
        self.assertRedirects(response, reverse("sector_page", kwargs={"slug": "sector-150"}))
        lead = Lead.objects.get(phone="9876501234")
        self.assertEqual(lead.project, self.project)
        self.assertEqual(lead.interested_configuration, "Sector 150")

    def test_homepage_location_card_opens_the_sector_page(self):
        Location.objects.filter(pk=self.location.pk).update(is_featured=True)
        response = self.client.get(reverse("home"))
        self.assertContains(response, reverse("sector_page", kwargs={"slug": "sector-150"}))

    def test_dashboard_edits_sector_questions(self):
        user = User.objects.create_superuser("sector-editor", "editor@example.com", "pass")
        self.client.force_login(user)
        response = self.client.get(reverse("crm:location_edit", args=[self.location.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Frequently asked questions")
        self.assertContains(response, "Sourced price records")
        self.assertContains(response, reverse("sector_page", kwargs={"slug": "sector-150"}))

    def test_empty_sector_does_not_invent_inventory(self):
        Location.objects.create(name="Sector 150", city="Noida", slug="bare-150")
        response = self.page("bare-150")
        self.assertNotContains(response, "Connectivity &amp; Nearby Infrastructure")
        self.assertNotContains(response, "Frequently Asked Questions")
        self.assertNotContains(response, "Price Trends in Sector 150")
        self.assertContains(response, "Need Help Finding the Right Property in Sector 150?")
        self.assertContains(response, "Published properties in Sector 150 will appear here")
        self.assertNotContains(response, "ACE Arte")
        self.assertNotContains(response, "12,000+")
        self.assertNotContains(response, "Frenomily")
        self.assertNotContains(response, "Premium Residential Destination")
        self.assertNotContains(response, "Premium Residential Projects")
        self.assertNotContains(response, "Noida-Greater Noida Expressway")

    def test_blank_distance_is_not_replaced(self):
        response = self.page()
        self.assertContains(response, "Sector 148 Metro")
        self.assertNotContains(response, "mins")
