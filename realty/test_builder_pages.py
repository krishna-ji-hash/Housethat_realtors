from decimal import Decimal

from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse

from .models import Article, Builder, BuilderFAQ, Lead, Location, Project


class EmptyBuilderCatalogTests(TestCase):
    def test_empty_catalog_does_not_invent_builders(self):
        response = self.client.get(reverse("builders"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No builders match these filters yet")
        self.assertNotContains(response, "ACE Group")
        self.assertNotContains(response, "ATS Group")
        self.assertNotContains(response, "50+")
        self.assertNotContains(response, "800+")
        self.assertEqual(Builder.objects.count(), 0)
        self.assertEqual(self.client.get(reverse("builder_page", kwargs={"slug": "ace-group"})).status_code, 404)


class BuilderPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.noida = Location.objects.create(name="Sector 150", city="Noida", slug="b-sector-150")
        cls.gurgaon = Location.objects.create(name="Sector 65", city="Gurgaon", slug="b-sector-65")
        cls.ace = Builder.objects.create(
            name="Northwind Group",
            slug="northwind",
            tagline="Recorded tagline",
            about="A recorded developer description.",
            highlights="Recorded handover | Dates stay on each project",
            years_in_business=12,
            is_featured=True,
            is_published=True,
        )
        cls.other = Builder.objects.create(name="Quiet Group", slug="quiet", about="A second developer.")
        cls.hidden = Builder.objects.create(name="Hidden Group", slug="hidden", is_published=False)
        cls.project = Project.objects.create(
            name="River Court", slug="b-river-court", builder=cls.ace, location=cls.noida,
            price_from=Decimal("15500000"), bhk="3 BHK", property_type="apartment",
            status="construction", description="Recorded homes.",
            latitude=Decimal("28.421600"), longitude=Decimal("77.486200"),
        )
        cls.ready = Project.objects.create(
            name="Ready Court", slug="b-ready-court", builder=cls.ace, location=cls.noida,
            price_from=Decimal("9000000"), bhk="2 BHK", property_type="apartment",
            status="ready", description="Ready homes.",
        )
        Project.objects.create(
            name="Draft Court", slug="b-draft-court", builder=cls.ace, location=cls.noida,
            price_from=Decimal("1"), is_published=False, description="Hidden.",
            latitude=Decimal("28.420000"), longitude=Decimal("77.480000"),
        )
        Project.objects.create(
            name="Golf Court", slug="b-golf-court", builder=cls.other, location=cls.gurgaon,
            price_from=Decimal("8000000"), bhk="3 BHK", property_type="villa",
            status="new", description="Other city.",
        )
        BuilderFAQ.objects.create(builder=cls.ace, question="What is published here?", answer="Only saved answers.")
        BuilderFAQ.objects.create(builder=cls.ace, question="Hidden question?", answer="Not public.", is_published=False)
        Article.objects.create(title="Northwind note", slug="northwind-note", excerpt="About the builder.", body="Northwind Group details.", published=True)
        Article.objects.create(title="Other story", slug="other-story", excerpt="Elsewhere.", body="No developer name.", published=True)
        Article.objects.create(title="Secret note", slug="secret-note", excerpt="Hidden.", body="Northwind Group", published=False)

    def test_listing_uses_published_builders_and_real_counts(self):
        response = self.client.get(reverse("builders"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "India’s Most Trusted")
        self.assertContains(response, "Northwind Group")
        self.assertContains(response, "Quiet Group")
        self.assertContains(response, "Featured Builders")
        self.assertContains(response, "All Builders")
        self.assertNotContains(response, "Hidden Group")
        self.assertNotContains(response, "ACE Group")
        self.assertNotContains(response, "50+")
        self.assertNotContains(response, "800+")
        self.assertNotContains(response, "1L+")
        self.assertNotContains(response, "Happy Families")
        metrics = {label: value for value, label in response.context["metrics"]}
        self.assertEqual(metrics["Builders listed"], 2)
        self.assertEqual(metrics["Published projects"], 3)
        self.assertEqual(metrics["Years in business"], 12)
        self.assertContains(response, reverse("builders"))

    def test_filters_sort_and_pagination(self):
        by_city = self.client.get(reverse("builders"), {"city": "Gurgaon"})
        self.assertContains(by_city, "Quiet Group")
        self.assertNotContains(by_city, "Northwind Group")
        by_status = self.client.get(reverse("builders"), {"status": "construction"})
        self.assertContains(by_status, "Northwind Group")
        self.assertNotContains(by_status, "Quiet Group")
        by_type = self.client.get(reverse("builders"), {"property_type": "villa"})
        self.assertContains(by_type, "Quiet Group")
        self.assertNotContains(by_type, "Northwind Group")
        by_name = self.client.get(reverse("builders"), {"q": "quiet"})
        self.assertContains(by_name, "Quiet Group")
        self.assertNotContains(by_name, "Northwind Group")
        Builder.objects.create(name="Alpha Group", slug="alpha")
        ordered = self.client.get(reverse("builders"), {"sort": "name"})
        directory = ordered.content.decode().split('id="directory"', 1)[1]
        self.assertLess(directory.index("Alpha Group"), directory.index("Northwind Group"))
        for index in range(9):
            Builder.objects.create(name=f"Extra Builder {index}", slug=f"extra-{index}")
        page_two = self.client.get(reverse("builders"), {"page": 2})
        self.assertEqual(page_two.status_code, 200)
        self.assertContains(page_two, 'aria-current="page">2')

    def test_profile_hides_unpublished_records(self):
        response = self.client.get(reverse("builder_page", kwargs={"slug": "northwind"}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Recorded tagline")
        self.assertContains(response, "River Court")
        self.assertContains(response, "Ready Court")
        self.assertNotContains(response, "Draft Court")
        self.assertContains(response, "What is published here?")
        self.assertNotContains(response, "Hidden question?")
        self.assertContains(response, "Northwind note")
        self.assertNotContains(response, "Secret note")

    def test_unpublished_builder_is_404_without_preview(self):
        self.assertEqual(self.client.get(reverse("builder_page", kwargs={"slug": "hidden"})).status_code, 404)
        staff = User.objects.create_user("editor", password="pass12345", is_staff=True)
        staff.user_permissions.add(Permission.objects.get(codename="change_builder"))
        self.client.force_login(staff)
        preview = self.client.get(reverse("builder_page", kwargs={"slug": "hidden"}) + "?preview=1")
        self.assertEqual(preview.status_code, 200)
        self.assertContains(preview, "noindex")

    def test_enquiry_from_profile(self):
        self.client.post(reverse("inquiry"), {
            "name": "Kiran Shah", "phone": "9876509999", "consent": "on",
            "intent": "callback", "source": "Builder page", "project": self.project.pk,
            "next": reverse("builder_page", kwargs={"slug": "northwind"}),
        })
        self.assertEqual(Lead.objects.get(phone="9876509999").project, self.project)
