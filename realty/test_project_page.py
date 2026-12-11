from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from crm.models import AuditLog
from crm.tests import CRMTestCase

from .models import (
    ConstructionUpdate,
    FloorPlan,
    InventoryUnit,
    Lead,
    LocationAmenity,
    Project,
    ProjectAmenity,
    ProjectFAQ,
    Tower,
)


class ProjectPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from .models import Builder, Location

        cls.location = Location.objects.create(name="Sector 150", city="Noida", slug="sector-150")
        cls.other = Location.objects.create(name="Sector 43", city="Gurgaon", slug="sector-43")
        cls.builder = Builder.objects.create(name="Northwind Group", slug="northwind", about="Northwind builds homes.")
        cls.project = Project.objects.create(
            name="River Court", slug="river-court", builder=cls.builder, location=cls.location,
            price_from=Decimal("15500000"), bhk="3 BHK", area_sqft=Decimal("1800"),
            description="Homes recorded for this project.", short_description="A recorded residential project.",
            highlights="Clubhouse\nCovered parking",
        )
        FloorPlan.objects.create(
            project=cls.project, configuration="3 BHK", title="3 BHK", super_area_sqft=Decimal("1800"),
            carpet_area_sqft=Decimal("1100"), price=Decimal("15500000"),
        )
        ProjectAmenity.objects.create(project=cls.project, kind="pool")
        ProjectFAQ.objects.create(project=cls.project, question="When is possession?", answer="The date is on the page when recorded.")
        ProjectFAQ.objects.create(project=cls.project, question="Private question?", answer="Hidden.", is_published=False)
        LocationAmenity.objects.create(location=cls.location, category="metro", name="Sector 150 Metro", distance_note="")
        cls.neighbour = Project.objects.create(
            name="Neighbour Court", slug="neighbour-court", builder=cls.builder, location=cls.location,
            price_from=Decimal("9000000"), bhk="2 BHK", area_sqft=Decimal("1100"), description="Neighbour.",
        )
        cls.draft = Project.objects.create(
            name="Draft Court", slug="draft-court", builder=cls.builder, location=cls.location,
            price_from=Decimal("1"), is_published=False, description="Draft.",
        )
        cls.tower = Tower.objects.create(project=cls.project, name="Tower A", configurations="3 BHK", total_units=10, status="construction")
        Tower.objects.create(project=cls.project, name="Hidden Tower", is_published=False)
        InventoryUnit.objects.create(
            project=cls.project, tower=cls.tower, unit_number="A-101", floor="1", configuration="3 BHK",
            super_area_sqft=Decimal("1800"), price=Decimal("15500000"), status="available", is_public=True,
        )
        InventoryUnit.objects.create(
            project=cls.project, tower=cls.tower, unit_number="A-102", floor="1", configuration="4 BHK",
            status="sold", is_public=True,
        )
        InventoryUnit.objects.create(
            project=cls.project, tower=cls.tower, unit_number="A-SECRET", floor="2", configuration="3 BHK",
            status="available", is_public=False,
        )
        ConstructionUpdate.objects.create(
            project=cls.project, title="Structure recorded", body="Work noted by the developer.",
            happened_on=date(2026, 9, 1), is_published=True,
        )
        ConstructionUpdate.objects.create(
            project=cls.project, title="Internal note", body="Not for the website.",
            happened_on=date(2026, 8, 1), is_published=False,
        )

    def page(self, slug="river-court", **params):
        return self.client.get(reverse("project_page", kwargs={"slug": slug}), params)

    def test_published_page_uses_database_content(self):
        response = self.page()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "River Court")
        self.assertContains(response, "Northwind Group")
        self.assertContains(response, "Sector 150")
        self.assertContains(response, "₹1.55 Cr")
        self.assertContains(response, "Tower A")
        self.assertContains(response, "A-101")
        self.assertContains(response, "Swimming Pool")
        self.assertContains(response, "Structure recorded")
        self.assertContains(response, "When is possession?")
        self.assertContains(response, "Neighbour Court")
        self.assertContains(response, "FAQPage")
        self.assertNotContains(response, "ACE Arte")
        self.assertNotContains(response, "A-SECRET")
        self.assertNotContains(response, "Hidden Tower")
        self.assertNotContains(response, "Internal note")
        self.assertNotContains(response, "Private question?")
        self.assertNotContains(response, "Land area")
        self.assertNotContains(response, "Draft Court")
        self.assertEqual(self.client.get(self.project.get_absolute_url()).status_code, 200)

    def test_sitemap_lists_published_projects_only(self):
        index = self.client.get(reverse("sitemap"))
        self.assertContains(index, "sitemap-projects.xml")
        sitemap = self.client.get("/sitemap-projects.xml")
        self.assertContains(sitemap, self.project.get_absolute_url())
        self.assertNotContains(sitemap, self.draft.get_absolute_url())
        showcase = self.page()
        self.assertContains(
            showcase,
            f'<link rel="canonical" href="http://testserver{self.project.get_absolute_url()}">',
            html=False,
        )
        self.assertContains(showcase, 'content="noindex,follow"', html=False)

    def test_unpublished_missing_and_anonymous_preview_are_hidden(self):
        self.assertEqual(self.page("draft-court").status_code, 404)
        self.assertEqual(self.page("missing-project").status_code, 404)
        self.assertEqual(self.page("draft-court", preview="1").status_code, 404)
        self.project.archived_at = timezone.now()
        self.project.save()
        self.assertEqual(self.page().status_code, 404)

    def test_staff_can_preview_a_draft(self):
        user = User.objects.create_user("previewer", password="x", is_staff=True)
        from django.contrib.auth.models import Permission
        user.user_permissions.add(Permission.objects.get(codename="change_project"))
        self.client.force_login(user)
        response = self.page("draft-court", preview="1")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "noindex")
        self.assertContains(response, "Draft Court")
        self.assertNotContains(response, "FAQPage")

    def test_inventory_filters_and_blank_distance(self):
        response = self.page(configuration="4 BHK", status="sold")
        self.assertContains(response, "A-102")
        self.assertNotContains(response, "A-101")
        self.assertContains(response, "Sector 150 Metro")
        self.assertNotContains(response, "minutes")

    def test_callback_creates_a_project_lead(self):
        response = self.client.post(reverse("inquiry"), {
            "name": "Meera Shah",
            "phone": "9876543210",
            "email": "meera@example.com",
            "consent": "on",
            "project": self.project.pk,
            "interest": "3 BHK",
            "intent": "callback",
            "source": "Project page",
            "next": reverse("project_page", kwargs={"slug": self.project.slug}),
        })
        self.assertEqual(response.status_code, 302)
        lead = Lead.objects.get(phone="9876543210")
        self.assertEqual(lead.project, self.project)
        self.assertEqual(lead.intent, "callback")
        self.assertEqual(lead.interested_configuration, "3 BHK")
        self.assertTrue(lead.consent)

    def test_site_visit_creates_lead_without_preferred_date(self):
        """Public Schedule a Visit collects name/phone/email only; CRM schedules the slot."""
        payload = {
            "name": "Meera Shah", "phone": "9876543211", "consent": "on", "project": self.project.pk,
            "intent": "site_visit", "source": "Project page",
            "next": reverse("project_page", kwargs={"slug": self.project.slug}),
        }
        self.client.post(reverse("inquiry"), payload)
        lead = Lead.objects.get(phone="9876543211")
        self.assertEqual(lead.intent, "site_visit")
        self.assertFalse(lead.preferred_visit_date)


class ProjectSiteAdminTests(CRMTestCase):
    def test_editor_manages_site_data_and_seo_cannot(self):
        self.login(self.editor)
        url = reverse("crm:project_site", args=[self.project.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, {"action": "tower", "tower-name": "Tower A", "tower-configurations": "3 BHK", "tower-is_published": "on"})
        self.client.post(url, {"action": "tower", "tower-name": "Tower A"})
        self.assertEqual(Tower.objects.filter(project=self.project).count(), 1)
        tower = Tower.objects.get(project=self.project)
        self.client.post(url, {
            "action": "unit", "unit-tower": tower.pk, "unit-unit_number": "A-101", "unit-floor": "1",
            "unit-configuration": "3 BHK", "unit-status": "available",
        })
        unit = InventoryUnit.objects.get(unit_number="A-101")
        self.assertFalse(unit.is_public)
        self.client.post(url, {
            "action": "update", "update-happened_on": "2026-10-01", "update-title": "Slab recorded",
            "update-is_published": "on",
        })
        self.assertTrue(AuditLog.objects.filter(action="project.tower_added", target_id=self.project.pk).exists())
        self.client.logout()
        public = self.client.get(reverse("project_page", kwargs={"slug": self.project.slug}))
        self.assertContains(public, "Tower A")
        self.assertNotContains(public, "A-101")
        self.assertContains(public, "Slab recorded")
        self.login(self.seo)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.login(self.agent)
        self.assertEqual(self.client.get(url).status_code, 403)
