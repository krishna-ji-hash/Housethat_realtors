from django.test import TestCase
from django.urls import reverse

from .models import CompanyPage, SiteSection


class RequestedPublicFeatureTests(TestCase):
    def test_disclaimer_uses_company_page_cms(self):
        page = CompanyPage.load()
        page.disclaimer_hero_title = "Important Project Notice"
        page.disclaimer_body = "<h2>Verify first</h2><p>Confirm current details independently.</p>"
        page.disclaimer_seo_title = "Project Disclaimer"
        page.save()

        response = self.client.get(reverse("disclaimer"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "realty/company/legal_doc.html")
        self.assertContains(response, "Important Project Notice")
        self.assertContains(response, "Confirm current details independently.")
        self.assertContains(response, "Project Disclaimer")

    def test_home_hides_empty_testimonials_section(self):
        SiteSection.ensure_defaults()
        SiteSection.objects.filter(key="home_testimonials").update(is_enabled=True)

        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'id="testimonials"', html=False)
        self.assertNotContains(response, "is-placeholder")
