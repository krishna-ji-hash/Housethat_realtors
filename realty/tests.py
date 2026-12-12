import re
import shutil
import tempfile
from datetime import date
from decimal import Decimal
from io import BytesIO

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import QueryDict
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .listing import parse_price, read_filters
from .models import (
    Builder,
    FloorPlan,
    Lead,
    Location,
    LocationAmenity,
    Project,
    ProjectAmenity,
    ProjectFAQ,
    ProjectImage,
    SiteSetting,
    Testimonial,
)
from .templatetags.realty_tags import webp


class ParsePriceTests(TestCase):
    def test_units_and_bare_numbers(self):
        self.assertEqual(parse_price("75L"), 7_500_000)
        self.assertEqual(parse_price("1.5 Cr"), 15_000_000)
        self.assertEqual(parse_price("₹2 Cr"), 20_000_000)
        self.assertEqual(parse_price("80"), 8_000_000)
        self.assertEqual(parse_price("6,500,000"), 6_500_000)
        self.assertIsNone(parse_price("cheap"))
        self.assertIsNone(parse_price("0"))

    def test_reversed_ranges_are_swapped_and_bad_values_dropped(self):
        state = read_filters(QueryDict("min_price=2Cr&max_price=50L&min_area=2000&max_area=900&sort=evil&bhk=9&sector=x"))
        self.assertEqual((state["min_price"], state["max_price"]), (5_000_000, 20_000_000))
        self.assertEqual((state["min_area"], state["max_area"]), (900, 2000))
        self.assertEqual(state["sort"], "placement")
        self.assertEqual(state["bhk"], [])
        self.assertEqual(state["sector"], [])
        self.assertEqual(state["segment"], "")
        self.assertEqual(read_filters(QueryDict("segment=residential"))["segment"], "residential")
        self.assertEqual(read_filters(QueryDict("segment=luxury"))["segment"], "")


class ListingPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.noida = Location.objects.create(name="Sector 150", city="Noida", slug="sector-150")
        cls.gurgaon = Location.objects.create(name="Golf Course Road", city="Gurgaon", slug="gcr")
        cls.alpha = Builder.objects.create(name="Alpha Developers", slug="alpha")
        cls.beta = Builder.objects.create(name="Beta Homes", slug="beta")
        LocationAmenity.objects.create(location=cls.noida, category="metro", name="Aqua Line station")

        def make(slug, **kw):
            data = {
                "name": slug.replace("-", " ").title(),
                "slug": slug,
                "builder": cls.alpha,
                "location": cls.noida,
                "price_from": Decimal("10000000"),
                "bhk": "3 BHK",
                "area_sqft": 1500,
            }
            data.update(kw)
            return Project.objects.create(**data)

        cls.cheap = make("cheap-flat", price_from=Decimal("4500000"), bhk="2 BHK", area_sqft=950, status="ready")
        cls.mid = make("mid-tower", price_from=Decimal("12000000"), bhk="3, 4 BHK", verified_at=date(2026, 9, 1))
        cls.villa = make(
            "gurgaon-villa", location=cls.gurgaon, builder=cls.beta, property_type="villa",
            price_from=Decimal("60000000"), bhk="5 BHK", area_sqft=5200, rera_number="RERA-1",
        )
        cls.office = make("office-hub", category="commercial", property_type="office", bhk="", area_sqft=0)
        make("hidden-draft", is_published=False)
        make("old-archive", archived_at=timezone.now())
        for i in range(14):
            make(f"bulk-{i:02d}", location=cls.gurgaon, builder=cls.beta, price_from=Decimal("30000000") + i)

    def get(self, query=""):
        return self.client.get(reverse("listing") + query)

    def names(self, response):
        return {p.name for p in response.context["projects"]}

    def test_hides_unpublished_and_archived_and_paginates(self):
        response = self.get()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["result_count"], 18)
        self.assertEqual(len(response.context["projects"]), 8)
        self.assertNotContains(response, "Hidden Draft")
        self.assertNotContains(response, "Old Archive")
        self.assertContains(response, "Showing <strong>1–8</strong> of <strong>18</strong>", html=False)
        self.assertIn("residential", response.context["stats"])
        self.assertIn("commercial", response.context["stats"])
        page2 = self.get("?page=2")
        self.assertEqual(len(page2.context["projects"]), 8)
        self.assertEqual(self.get("?page=999").context["page_obj"].number, 3)

    def test_pagination_links_keep_filters(self):
        response = self.get("?city=Gurgaon&sort=price_asc")
        self.assertContains(response, "?city=Gurgaon&amp;sort=price_asc&amp;page=2")

    def test_price_bhk_and_type_filters(self):
        self.assertEqual(self.names(self.get("?max_price=50L")), {"Cheap Flat"})
        self.assertEqual(self.names(self.get("?bhk=4")), {"Mid Tower"})
        self.assertEqual(self.names(self.get("?bhk=5")), {"Gurgaon Villa"})
        self.assertEqual(self.names(self.get("?property_type=villa&property_type=office")), {"Gurgaon Villa", "Office Hub"})

    def test_residential_segment_uses_existing_types(self):
        response = self.get("?segment=residential")
        self.assertEqual(response.context["result_count"], 17)
        self.assertNotIn("Office Hub", self.names(self.get("?segment=residential&location=Office")))
        self.assertEqual(self.names(self.get("?segment=residential&property_type=villa")), {"Gurgaon Villa"})
        self.assertContains(response, "Residential Properties")
        self.assertEqual(self.names(self.get("?segment=residential&property_type=office")), set())
        self.assertContains(self.get("?segment=residential&location=Nowhere"), "No properties match these filters")

    def test_location_sector_builder_and_status_filters(self):
        noida = self.get(f"?sector={self.noida.pk}")
        self.assertEqual(self.names(noida), {"Cheap Flat", "Mid Tower", "Office Hub"})
        self.assertContains(noida, "Residential Properties in Sector 150")
        self.assertEqual(self.get(f"?builder={self.beta.pk}").context["result_count"], 15)
        self.assertEqual(self.names(self.get("?project_status=verified")), {"Mid Tower"})
        self.assertEqual(self.names(self.get("?project_status=rera")), {"Gurgaon Villa"})
        self.assertEqual(self.names(self.get("?possession=ready")), {"Cheap Flat"})
        self.assertEqual(self.names(self.get("?category=commercial")), {"Office Hub"})
        self.assertEqual(self.get("?nearby=metro").context["result_count"], 3)
        self.assertEqual(self.names(self.get("?min_area=5000")), {"Gurgaon Villa"})

    def test_commercial_and_residencies_do_not_cross_contaminate(self):
        """Residential free-text types stay under Residencies; commercial under Commercial."""
        mistagged = Project.objects.create(
            name="Mistagged Residency",
            slug="mistagged-residency",
            builder=self.alpha,
            location=self.noida,
            category="commercial",
            property_type="Residecial apartment",
            price_from=Decimal("9000000"),
            bhk="3 BHK",
            area_sqft=1400,
            publication_status=Project.PUBLISHED,
            is_published=True,
        )
        commercial_names = self.names(self.get("?category=commercial"))
        residential_names = self.names(self.get("?segment=residential"))
        self.assertIn("Office Hub", commercial_names)
        self.assertNotIn("Mistagged Residency", commercial_names)
        self.assertIn("Mistagged Residency", residential_names)
        self.assertNotIn("Office Hub", residential_names)
        mistagged.delete()

    def test_sorting(self):
        asc = list(self.get("?sort=price_asc").context["projects"])
        self.assertEqual(asc[0].name, "Cheap Flat")
        desc = list(self.get("?sort=price_desc").context["projects"])
        self.assertEqual(desc[0].name, "Gurgaon Villa")

    def test_malformed_query_does_not_error(self):
        response = self.get("?page=abc&min_price=lots&sector=-4&builder=x&sort=drop&view=weird")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["state"]["view"], "grid")

    def test_empty_state_and_list_view(self):
        response = self.get("?location=Nowhere")
        self.assertContains(response, "No properties match these filters")
        self.assertContains(self.get("?view=list"), "lp-grid--list")

    def test_stats_are_real_counts(self):
        stats = self.get().context["stats"]
        self.assertEqual(stats["published"], 18)
        self.assertEqual(stats["verified"], 1)
        self.assertEqual(stats["builders"], 2)
        self.assertEqual(stats["filtered_total"], 18)
        self.assertEqual(stats["residential"] + stats["commercial"], 18)

    def test_rent_category_filters_rent_inventory(self):
        rent = Project.objects.create(
            name="Rent Flat",
            slug="rent-flat",
            builder=self.alpha,
            location=self.noida,
            category="rent",
            property_type="apartment",
            price_from=Decimal("45000"),
            bhk="2 BHK",
            area_sqft=900,
            publication_status=Project.PUBLISHED,
            is_published=True,
        )
        self.assertEqual(self.names(self.get("?category=rent")), {"Rent Flat"})
        self.assertNotIn("Office Hub", self.names(self.get("?category=rent")))
        self.assertEqual(read_filters(QueryDict("category=rent"))["category"], ["rent"])
        rent.delete()

    def test_cards_link_to_detail_and_enquiry(self):
        response = self.get("?location=Mid")
        self.assertContains(response, self.mid.get_absolute_url())
        self.assertContains(response, f'data-project="{self.mid.pk}"')
        self.assertContains(response, f"{self.mid.get_absolute_url()}#enquire")

    def test_favorite_toggle_marks_card(self):
        self.client.post(reverse("toggle_favorite", args=[self.mid.pk]), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        response = self.get("?location=Mid")
        self.assertIn(self.mid.pk, response.context["favorite_ids"])
        self.assertContains(response, 'aria-pressed="true"')

    def test_favorites_page_preserves_session_order(self):
        first = self.cheap
        second = self.mid
        self.client.post(reverse("toggle_favorite", args=[first.pk]), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.client.post(reverse("toggle_favorite", args=[second.pk]), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        page = self.client.get(reverse("favorites"))
        names = [p.name for p in page.context["projects"]]
        self.assertEqual(names, [first.name, second.name])


class EnquiryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        location = Location.objects.create(name="Sector 150", city="Noida", slug="s150")
        builder = Builder.objects.create(name="Alpha", slug="alpha")
        cls.project = Project.objects.create(
            name="Mid Tower", slug="mid", builder=builder, location=location, price_from=Decimal("9000000")
        )

    def setUp(self):
        cache.clear()

    def test_ajax_enquiry_creates_lead(self):
        response = self.client.post(
            reverse("inquiry"),
            {"name": "Asha", "phone": "98765 43210", "project": self.project.pk, "intent": "inquiry",
             "source": "Listing enquiry", "consent": "on"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        lead = Lead.objects.get()
        self.assertEqual((lead.project, lead.source, lead.phone), (self.project, "Listing enquiry", "9876543210"))

    def test_ajax_enquiry_returns_field_errors(self):
        response = self.client.post(
            reverse("inquiry"), {"name": "", "phone": "123", "intent": "callback"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()["errors"]), {"name", "phone", "consent"})
        self.assertFalse(Lead.objects.exists())

    def test_long_source_is_trimmed(self):
        self.client.post(reverse("inquiry"), {"name": "A", "phone": "9876543210", "consent": "on", "source": "x" * 200})
        self.assertEqual(len(Lead.objects.get().source), 60)

    def test_interest_is_saved_in_message(self):
        self.client.post(reverse("inquiry"), {
            "name": "A", "phone": "9876543210", "consent": "on", "interest": "4 BHK", "message": "Call after 6",
        })
        lead = Lead.objects.get()
        self.assertEqual(lead.interested_configuration, "4 BHK")
        self.assertEqual(lead.message, "Call after 6")

    def test_honeypot_submission_is_dropped(self):
        response = self.client.post(
            reverse("inquiry"),
            {"name": "Bot", "phone": "9876543210", "consent": "on", "company_website": "http://spam.example"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertTrue(response.json()["ok"])
        self.assertFalse(Lead.objects.exists())

    def test_rate_limit_blocks_floods(self):
        for i in range(6):
            self.client.post(reverse("inquiry"), {"name": "A", "phone": f"987654321{i}", "consent": "on"})
        response = self.client.post(reverse("inquiry"), {"name": "A", "phone": "9876543219", "consent": "on"},
                                    HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(Lead.objects.count(), 6)


class DetailPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.s150 = Location.objects.create(name="Sector 150", city="Noida", slug="s150")
        cls.gurgaon = Location.objects.create(name="Golf Course Road", city="Gurgaon", slug="gcr")
        cls.builder = Builder.objects.create(name="Alpha Developers", slug="alpha", about="Alpha builds homes.")
        cls.project = Project.objects.create(
            name="Alpha Arte", slug="alpha-arte", builder=cls.builder, location=cls.s150, price_from=Decimal("16900000"),
            bhk="3, 4 BHK", area_sqft=1926, area_max_sqft=4400, rera_number="UPRERAPRJ000001", possession_note="Dec 2028",
            description="A residential project.", highlights="Clubhouse access\n\n- Corner units",
            video_url="https://youtu.be/abc_DEF-123", latitude=Decimal("28.4166"), longitude=Decimal("77.491"),
        )
        FloorPlan.objects.create(project=cls.project, configuration="3 BHK", title="3 BHK + 3T", super_area_sqft=1926,
                                 carpet_area_sqft=1250, price=Decimal("16900000"))
        FloorPlan.objects.create(project=cls.project, configuration="4 BHK", super_area_sqft=2900)
        ProjectAmenity.objects.create(project=cls.project, kind="pool")
        ProjectFAQ.objects.create(project=cls.project, question="Is it RERA registered?", answer="Yes.")
        ProjectFAQ.objects.create(project=cls.project, question="Hidden question?", answer="No.", is_published=False)
        Testimonial.objects.create(name="Ravi", quote="Helpful team.", project=cls.project, is_approved=True)
        Testimonial.objects.create(name="Pending", quote="Not yet approved.", project=cls.project)
        cls.neighbour = Project.objects.create(name="Neighbour Homes", slug="neighbour", builder=cls.builder,
                                               location=cls.s150, price_from=Decimal("9000000"))
        cls.far = Project.objects.create(name="Far Villa", slug="far", builder=cls.builder, location=cls.gurgaon,
                                         price_from=Decimal("50000000"))
        Project.objects.create(name="Draft Tower", slug="draft", builder=cls.builder, location=cls.s150,
                               price_from=Decimal("1"), is_published=False)

    def get(self, project=None):
        return self.client.get((project or self.project).get_absolute_url())

    def test_unpublished_and_archived_return_404(self):
        self.assertEqual(self.client.get("/properties/draft/").status_code, 404)
        self.project.archived_at = timezone.now()
        self.project.save()
        self.assertEqual(self.get().status_code, 404)
        self.assertEqual(self.client.get("/properties/no-such-project/").status_code, 404)

    def test_core_details_breadcrumb_and_seo(self):
        response = self.get()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<h1>Alpha Arte</h1>", html=True)
        self.assertContains(response, "₹1.69 Cr")
        self.assertContains(response, "1926 – 4400 Sq.Ft.")
        self.assertContains(response, "UPRERAPRJ000001")
        self.assertContains(response, "Dec 2028")
        self.assertContains(response, f'href="{reverse("sector_page", kwargs={"slug": self.s150.slug})}"')
        self.assertContains(response, "Property Details")
        self.assertContains(response, '<link rel="canonical" href="http://testserver/properties/alpha-arte/">', html=False)
        self.assertContains(response, "<title>Alpha Arte in Sector 150, Noida | HouseThat Realtors</title>", html=False)

    def test_only_recorded_content_is_shown(self):
        response = self.get()
        self.assertEqual(list(response.context["plan_groups"]), ["3 BHK", "4 BHK"])
        self.assertContains(response, "3 BHK + 3T")
        self.assertContains(response, "Swimming Pool")
        self.assertNotContains(response, "Gymnasium")
        self.assertContains(response, "Is it RERA registered?")
        self.assertNotContains(response, "Hidden question?")
        self.assertContains(response, "Helpful team.")
        self.assertNotContains(response, "Not yet approved.")
        self.assertNotContains(response, "Years in real estate")
        self.assertNotContains(response, "Details verified")
        self.assertEqual(self.project.highlight_list, ["Clubhouse access", "Corner units"])

    def test_empty_project_uses_recorded_configuration_and_empty_states(self):
        response = self.get(self.neighbour)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Floor plan on request")
        self.assertContains(response, "Property Details")
        self.assertNotContains(response, "Amenities will be listed once the developer confirms them.")
        self.assertNotContains(response, 'href="#amenities"')
        self.assertNotContains(response, 'href="#specifications"')
        self.assertNotContains(response, 'href="#faqs"')
        self.assertContains(response, "Exact map pin will appear once coordinates are recorded.")
        self.assertNotContains(response, "<iframe")

    def test_map_video_and_interest_options(self):
        response = self.get()
        self.assertContains(response, "openstreetmap.org/export/embed.html")
        self.assertContains(response, "https://www.google.com/maps/search/?api=1&amp;query=28.416600,77.491000")
        self.assertContains(response, "https://www.youtube-nocookie.com/embed/abc_DEF-123")
        self.assertEqual(response.context["interest_options"], ["3 BHK", "4 BHK"])

    def test_similar_prefers_same_sector_and_hides_drafts(self):
        similar = self.get().context["similar"]
        self.assertEqual([p.name for p in similar], ["Neighbour Homes", "Far Villa"])
        self.assertEqual(self.get().context["similar_city"], "")

    def test_brochure_link_only_when_uploaded(self):
        self.assertContains(self.get(), "Request Brochure")
        self.assertNotContains(self.get(), "Download Brochure")

    def test_video_url_parsing(self):
        cases = {
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10": "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
            "https://vimeo.com/123456": "https://player.vimeo.com/video/123456",
            "https://example.com/video.mp4": "",
            "https://www.youtube.com/watch?v=<script>": "",
        }
        for url, expected in cases.items():
            self.assertEqual(Project(video_url=url).video_embed_url, expected, url)


class WebpFilterTests(TestCase):
    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)

    def test_creates_resized_webp_once(self):
        from PIL import Image

        with override_settings(MEDIA_ROOT=self.media):
            buffer = BytesIO()
            Image.new("RGB", (1200, 800), "navy").save(buffer, "PNG")
            location = Location.objects.create(name="S", city="Noida", slug="s")
            builder = Builder.objects.create(name="B", slug="b")
            project = Project.objects.create(name="P", slug="p", builder=builder, location=location, price_from=1)
            photo = ProjectImage.objects.create(project=project, image=SimpleUploadedFile("tower.png", buffer.getvalue()))
            url = webp(photo.image, 640)
            self.assertTrue(url.endswith("-tower-640.webp"))
            self.assertTrue(photo.image.name.startswith("projects/gallery/"))
            stem = photo.image.name.rsplit(".", 1)[0]
            stored = Image.open(f"{self.media}/cache/{stem}-640.webp")
            self.assertEqual(stored.size, (640, 427))
            self.assertEqual(webp(photo.image, 640), url)
            self.assertEqual(webp(None), "")


class FooterAndPagesTests(TestCase):
    def test_footer_shows_only_configured_contact_and_social(self):
        response = self.client.get(reverse("listing"))
        self.assertNotContains(response, "tel:")
        self.assertNotContains(response, "mailto:")
        self.assertNotContains(response, 'class="sf-social"')
        settings = SiteSetting.load()
        settings.phone = "+91 98765 43210"
        settings.email = "hello@example.com"
        settings.instagram_url = "https://instagram.com/housethat"
        settings.save()
        response = self.client.get(reverse("listing"))
        self.assertContains(response, 'href="tel:+919876543210"')
        self.assertContains(response, 'href="mailto:hello@example.com"')
        self.assertContains(response, "https://instagram.com/housethat")
        self.assertContains(response, reverse("disclaimer"))
        self.assertContains(response, reverse("sitemap"))

    def test_homepage_keeps_original_footer(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, 'class="footer"')
        self.assertNotContains(response, 'class="sf"')
        self.assertNotContains(response, "listing.css")

    def test_disclaimer_page(self):
        response = self.client.get(reverse("disclaimer"))
        self.assertContains(response, "Disclaimer")


class HeaderNavTests(TestCase):
    def nav_html(self, path="/"):
        html = self.client.get(path).content.decode()
        start = html.index('id="navigation"')
        return html[start : html.index("</nav>", start)]

    def test_primary_menu_routes_and_order(self):
        nav = self.nav_html()
        listing = reverse("listing")
        expected = [
            reverse("home"),
            f"{listing}?category=buy",
            f"{listing}?category=commercial",
            f"{listing}?segment=residential",
            f"{listing}?possession=new",
            f"{listing}?possession=pre",
            f"{listing}?possession=ready",
            reverse("insights"),
            f'{reverse("insights")}?category=market-updates',
            f'{reverse("insights")}?category=case-study',
            reverse("web_stories"),
            reverse("about_us"),
            reverse("contact_us"),
            reverse("contact_us"),
        ]
        hrefs = re.findall(r'href="([^"]+)"', nav)
        self.assertEqual(hrefs, expected)
        self.assertIn("Buy Properties", nav)
        self.assertIn("Luxury Residencies", nav)
        self.assertIn("New Launch", nav)
        self.assertIn("Pre Launch", nav)
        self.assertIn("Ready to Move", nav)
        self.assertIn("Case Study", nav)
        self.assertIn("Blogs and Insights", nav)
        self.assertNotIn("Rent Properties", nav)
        self.assertNotIn(">Locations<", nav)
        self.assertNotIn(">Builders<", nav)
        self.assertIn("nav-cta-panel", nav)
        self.assertIn("Schedule a Visit", nav)
        self.assertIn('aria-controls="nav-properties"', nav)
        self.assertIn('aria-controls="nav-projects"', nav)
        self.assertIn('aria-controls="nav-insights"', nav)
        self.assertIn('aria-controls="nav-about"', nav)

    def test_active_states(self):
        listing = self.nav_html(reverse("listing") + "?segment=residential")
        self.assertIn('aria-current="page">Luxury Residencies', listing)
        buy = self.nav_html(reverse("listing") + "?category=buy")
        self.assertIn('aria-current="page">Buy Properties', buy)
        about = self.nav_html(reverse("contact_us"))
        self.assertIn('aria-current="page">Contact Us', about)
        insights = self.nav_html(reverse("insights") + "?category=market-updates")
        self.assertIn("Market Updates", insights)

    def test_schedule_visit_dialog_is_on_every_page(self):
        html = self.client.get(reverse("contact_us")).content.decode()
        self.assertIn('data-visit-open', html)
        self.assertIn('id="visit-dialog"', html)
        self.assertIn("Schedule a Visit", html)
