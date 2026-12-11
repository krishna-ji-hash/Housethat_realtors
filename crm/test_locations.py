import json

from django.urls import reverse

from realty.models import Location

from .tests import CRMTestCase


class LocationManagerTests(CRMTestCase):
    def _formset_prefix(self, prefix):
        return {
            f"{prefix}-TOTAL_FORMS": "0",
            f"{prefix}-INITIAL_FORMS": "0",
            f"{prefix}-MIN_NUM_FORMS": "0",
            f"{prefix}-MAX_NUM_FORMS": "1000",
        }

    def test_location_manager_renders_and_saves_fields(self):
        self.login(self.editor)
        other = Location.objects.create(name="Sector 137", city="Noida", slug="sector-137")
        url = reverse("crm:location_edit", args=[self.location.pk])
        html = self.client.get(url).content.decode()
        for text in (
            "Location Manager",
            "Location Name",
            "Country",
            "State",
            "City",
            "Area / Locality",
            "Complete Address",
            "Postal Code",
            "Business Phone",
            "Google Maps URL",
            "Google Business Profile URL",
            "Service Areas",
            "Location Image",
            "Opening Hours",
            "Location Description",
            "Location SEO Title",
            "Location Meta Description",
            "Enable automatic schema",
            "Save Location Settings",
        ):
            self.assertIn(text, html)

        payload = {
            "name": self.location.name,
            "country": "India",
            "state": "Uttar Pradesh",
            "city": "Noida",
            "area": "Greater Noida West",
            "address": "Near Expressway, Sector 150",
            "postal_code": "201310",
            "slug": self.location.slug,
            "eyebrow": "",
            "summary": "Prime residential sector.",
            "about": "Connected sector with metro and expressway access.",
            "highlights": "",
            "reasons": "",
            "video_url": "",
            "latitude": "28.420100",
            "longitude": "77.520200",
            "business_phone": "+91 98765 43210",
            "google_maps_url": "https://maps.google.com/?q=Sector+150",
            "google_business_url": "https://g.page/housethat",
            "service_areas": [str(other.pk)],
            "opening_hours": "Mo-Sa 10:00-19:00",
            "seo_title": "Sector 150 Noida Homes",
            "seo_description": "Explore projects and connectivity in Sector 150, Noida.",
            "schema_auto": "on",
            "schema_type": "Place",
            "display_order": "0",
            "is_featured": "on",
        }
        payload.update(self._formset_prefix("faqs"))
        payload.update(self._formset_prefix("places"))
        payload.update(self._formset_prefix("prices"))
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, 302, response.content.decode()[:500])

        self.location.refresh_from_db()
        self.assertEqual(self.location.state, "Uttar Pradesh")
        self.assertEqual(self.location.area, "Greater Noida West")
        self.assertEqual(self.location.postal_code, "201310")
        self.assertEqual(self.location.business_phone, "+91 98765 43210")
        self.assertEqual(self.location.opening_hours, "Mo-Sa 10:00-19:00")
        self.assertTrue(self.location.schema_auto)
        self.assertEqual(self.location.schema_type, "")
        self.assertEqual(list(self.location.service_areas.values_list("pk", flat=True)), [other.pk])
        self.assertEqual(self.location.resolved_schema_type(), "RealEstateAgent")

        schema = json.loads(self.location.resolved_schema_json("https://example.com/sectors/sector-150/"))
        self.assertEqual(schema["@type"], "RealEstateAgent")
        self.assertEqual(schema["telephone"], "+91 98765 43210")
        self.assertEqual(schema["address"]["postalCode"], "201310")
        self.assertEqual(schema["address"]["addressRegion"], "Uttar Pradesh")
        self.assertEqual(schema["areaServed"][0]["name"], "Sector 137, Noida")
        self.assertEqual(schema["geo"]["latitude"], 28.4201)

        public = self.client.get(self.location.get_absolute_url())
        self.assertEqual(public.status_code, 200)
        body = public.content.decode()
        self.assertIn("Sector 150 Noida Homes", body)
        self.assertIn("RealEstateAgent", body)
        self.assertIn("application/ld+json", body)

    def test_auto_schema_falls_back_to_local_business(self):
        blank = Location(name="Yamuna Expressway", city="Noida", slug="yamuna", schema_auto=True)
        self.assertEqual(blank.resolved_schema_type(), "LocalBusiness")
        self.assertEqual(blank.resolved_seo_title(), "Yamuna Expressway, Noida")
        manual = Location(name="Office Hub", city="Noida", schema_auto=False, schema_type="RealEstateOffice")
        self.assertEqual(manual.resolved_schema_type(), "RealEstateOffice")
