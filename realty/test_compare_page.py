from datetime import date
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import FloorPlan, Lead, Location, LocationAmenity, Project, ProjectAmenity, Tower
from .models import Builder


class EmptyCompareCatalogTests(TestCase):
    def test_empty_catalog_does_not_invent_columns(self):
        response = self.client.get(reverse("compare"))
        self.assertContains(response, "Compare Properties")
        self.assertContains(response, "No properties selected")
        self.assertNotContains(response, "ACE Arte")
        self.assertNotContains(response, "UPRERAPRJ4512")
        self.assertEqual(Project.objects.count(), 0)
        self.assertEqual(Builder.objects.count(), 0)

    def test_unknown_slugs_are_ignored(self):
        response = self.client.get(reverse("compare"), {"p": "ace-arte"})
        self.assertContains(response, "No properties selected")
        self.assertNotContains(response, "ACE Arte")
        blocked = self.client.get(reverse("compare"), {"p": "", "add": "missing-project"})
        self.assertRedirects(blocked, reverse("compare") + "?p=", fetch_redirect_response=False)

    def test_search_does_not_invent_rows(self):
        response = self.client.get(reverse("compare_search"), {"q": "ats"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"], [])
        self.assertEqual(Project.objects.count(), 0)


class ComparePageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.noida = Location.objects.create(name="Sector 150", city="Noida", slug="c-sector-150")
        cls.builder = Builder.objects.create(name="Northwind Group", slug="northwind")
        cls.other = Builder.objects.create(name="Quiet Group", slug="quiet")
        cls.river = Project.objects.create(
            name="River Court", slug="c-river", builder=cls.builder, location=cls.noida,
            price_from=Decimal("16900000"), price_per_sqft=Decimal("10500"), bhk="3, 4 BHK",
            property_type="apartment", status="construction", description="Recorded homes.",
            area_sqft=Decimal("2030"), area_max_sqft=Decimal("4100"), carpet_area_sqft=Decimal("1220"),
            possession_note="Dec 2028", rera_number="UPRERA-REAL", rera_verified_at=date(2024, 1, 1),
            latitude=Decimal("28.421600"), longitude=Decimal("77.486200"),
        )
        cls.ready = Project.objects.create(
            name="Ready Court", slug="c-ready", builder=cls.other, location=cls.noida,
            price_from=Decimal("9000000"), bhk="2 BHK", property_type="apartment",
            status="ready", description="Ready homes.",
        )
        cls.hidden = Project.objects.create(
            name="Hidden Court", slug="c-hidden", builder=cls.builder, location=cls.noida,
            price_from=Decimal("1"), is_published=False, description="Hidden.",
        )
        FloorPlan.objects.create(
            project=cls.river, configuration="3 BHK", title="3 BHK",
            image=SimpleUploadedFile("plan.webp", b"RIFF"),
        )
        ProjectAmenity.objects.create(project=cls.river, kind="pool", name="Pool")
        Tower.objects.create(project=cls.river, name="A", total_units=120, is_published=True)
        LocationAmenity.objects.create(location=cls.noida, category="metro", name="Sector 150 Metro", distance_note="1.2 km")
        LocationAmenity.objects.create(location=cls.noida, category="school", name="Recorded School", distance_note="")

    def test_published_projects_replace_the_sample(self):
        response = self.client.get(reverse("compare"), {"p": "c-river,c-ready"})
        self.assertContains(response, "River Court")
        self.assertContains(response, "Ready Court")
        self.assertContains(response, "₹ 1.69 Cr")
        self.assertContains(response, "₹ 10,500 / sq.ft.")
        self.assertContains(response, "UPRERA-REAL")
        self.assertContains(response, "1.2 km")
        self.assertContains(response, "Not available")
        self.assertNotContains(response, "ACE Arte")
        self.assertNotContains(response, "not confirmed listings")
        self.assertNotContains(response, "Hidden Court")

    def test_rera_shows_and_missing_rate_stays_blank(self):
        self.ready.rera_number = "UPRERA-READY-99"
        self.ready.rera_verified_at = None
        self.ready.price_per_sqft = None
        self.ready.area_sqft = Decimal("1800")
        self.ready.save()
        response = self.client.get(reverse("compare"), {"p": "c-ready"})
        self.assertContains(response, "UPRERA-READY-99")
        self.assertContains(response, "Not available")
        self.assertNotContains(response, "₹ 5,000")

    def test_share_link_session_and_search_ignore_unpublished(self):
        session = self.client.session
        session["compare"] = [self.river.pk, self.hidden.pk]
        session.save()
        response = self.client.get(reverse("compare"))
        self.assertRedirects(response, reverse("compare") + "?p=c-river")
        followed = self.client.get(response.url)
        self.assertContains(followed, "River Court")
        self.assertNotContains(followed, "Hidden Court")
        found = self.client.get(reverse("compare_search"), {"q": "River"})
        row = found.json()["results"][0]
        self.assertEqual(row["slug"], "c-river")
        self.assertEqual(row["rera"], "UPRERA-REAL")
        self.assertNotIn("builder", row)
        page = self.client.get(reverse("compare"), {"p": "c-river"})
        self.assertContains(page, "RERA UPRERA-REAL")
        self.assertNotContains(page, "Northwind Group")
        hidden = self.client.get(reverse("compare_search"), {"q": "Hidden"})
        self.assertEqual(hidden.json()["results"], [])
        blocked = self.client.get(reverse("compare"), {"p": "c-river", "add": "c-hidden"})
        self.assertContains(self.client.get(blocked.url), "not available to compare")
        extras = []
        for index, label in enumerate(("North Court", "South Court", "East Court"), start=1):
            extras.append(Project.objects.create(
                name=label, slug=f"c-extra-{index}", builder=self.builder, location=self.noida,
                price_from=Decimal("10000000"), bhk="3 BHK", description="Recorded.",
            ))
        full = self.client.get(reverse("compare"), {
            "p": "c-river,c-ready,c-extra-1,c-extra-2",
            "add": "c-extra-3",
        })
        self.assertContains(self.client.get(full.url), "up to 4 properties")
        self.assertNotContains(self.client.get(full.url), "East Court")

    def test_enquiry_stores_the_selected_property(self):
        url = reverse("compare") + "?p=c-river,c-ready"
        blocked = self.client.post(reverse("inquiry"), {
            "name": "Bot",
            "phone": "9876501234",
            "consent": "on",
            "intent": "callback",
            "source": "Property comparison",
            "company_website": "http://spam.example",
            "next": url,
        })
        self.assertRedirects(blocked, url)
        self.assertFalse(Lead.objects.filter(phone="9876501234").exists())
        response = self.client.post(reverse("inquiry"), {
            "name": "Anika Shah",
            "phone": "9876501234",
            "consent": "on",
            "intent": "callback",
            "source": "Property comparison",
            "interest": "River Court, Ready Court",
            "message": "Comparing: River Court, Ready Court",
            "project": str(self.river.pk),
            "next": url,
        })
        self.assertRedirects(response, url)
        lead = Lead.objects.get(phone="9876501234")
        self.assertEqual(lead.project_id, self.river.pk)
        self.assertEqual(lead.source, "Property comparison")
        self.assertIn("River Court", lead.message)
        refused = self.client.post(reverse("inquiry"), {
            "name": "No Consent",
            "phone": "9876509999",
            "intent": "callback",
            "source": "Property comparison",
            "next": url,
        })
        self.assertEqual(refused.status_code, 302)
        self.assertFalse(Lead.objects.filter(phone="9876509999").exists())

    def test_wishlist_and_floor_plan_controls_are_present(self):
        response = self.client.get(reverse("compare"), {"p": "c-river"})
        self.assertContains(response, reverse("toggle_favorite", args=[self.river.pk]))
        self.assertContains(response, "View Floor Plans")
        self.assertContains(response, "28.4216")
