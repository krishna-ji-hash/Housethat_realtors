import json

from django.test import RequestFactory, TestCase
from django.urls import reverse

from realty.models import Builder, Location, Project, SEORedirect, SiteSetting
from realty.schema import (
    collection_page_graph,
    global_graph,
    organization_id,
    project_graph,
    sitelink_destinations,
    website_id,
)
from realty.seo_audit import score_project


class SEOAutomationTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.site = SiteSetting.load()
        self.site.company_name = "HouseThat Realtors"
        self.site.phone = "+91 99999 00000"
        self.site.save()
        self.builder = Builder.objects.create(name="Acme", slug="acme", is_published=True)
        self.location = Location.objects.create(name="Sector 150", city="Noida", slug="sector-150")
        self.project = Project.objects.create(
            name="Skyline",
            slug="skyline",
            builder=self.builder,
            location=self.location,
            price_from=1000000,
            publication_status=Project.PUBLISHED,
            is_published=True,
            property_type="apartment",
            category="buy",
        )

    def test_global_schema_uses_stable_ids_once(self):
        request = self.factory.get("/")
        request.META["HTTP_HOST"] = "testserver"
        graph = global_graph(request, self.site)
        types = [node["@type"] if isinstance(node["@type"], str) else node["@type"][0] for node in graph["@graph"]]
        self.assertIn("Organization", str(graph))
        self.assertIn("WebSite", types)
        self.assertIn("Service", types)
        self.assertEqual(graph["@graph"][0]["@id"], organization_id(request))
        self.assertEqual(graph["@graph"][1]["@id"], website_id(request))
        dumped = json.dumps(graph)
        self.assertIn("SearchAction", dumped)
        self.assertIn("{search_term_string}", dumped)
        self.assertIn("SiteNavigationElement", dumped)
        self.assertIn("Buy Properties", dumped)
        self.assertTrue(len(sitelink_destinations(request)) >= 8)
        home = self.client.get(reverse("home"))
        self.assertEqual(home.status_code, 200)
        body = home.content.decode()
        # One Organization definition; other nodes only reference the same @id.
        self.assertEqual(body.count('"@type": ["Organization", "RealEstateAgent"]'), 1)
        self.assertEqual(body.count('"@type": "WebSite"'), 1)
        self.assertEqual(body.count("application/ld+json"), 1)
        self.assertIn("SiteNavigationElement", body)

    def test_listing_and_hub_pages_emit_collection_schema(self):
        listing = self.client.get(reverse("listing"))
        self.assertEqual(listing.status_code, 200)
        listing_body = listing.content.decode()
        self.assertIn("CollectionPage", listing_body)
        self.assertIn("BreadcrumbList", listing_body)
        self.assertGreaterEqual(listing_body.count("application/ld+json"), 2)

        builders = self.client.get(reverse("builders"))
        self.assertEqual(builders.status_code, 200)
        self.assertIn("CollectionPage", builders.content.decode())

        builder_page = self.client.get(reverse("builder_page", kwargs={"slug": self.builder.slug}))
        self.assertEqual(builder_page.status_code, 200)
        builder_body = builder_page.content.decode()
        self.assertIn("#builder", builder_body)
        self.assertIn("BreadcrumbList", builder_body)

        insights = self.client.get(reverse("insights"))
        self.assertEqual(insights.status_code, 200)
        self.assertIn("CollectionPage", insights.content.decode())

        about = self.client.get(reverse("about_us"))
        self.assertEqual(about.status_code, 200)
        self.assertIn("AboutPage", about.content.decode())

        contact = self.client.get(reverse("contact_us"))
        self.assertEqual(contact.status_code, 200)
        self.assertIn("ContactPage", contact.content.decode())

        request = self.factory.get(reverse("listing"))
        request.META["HTTP_HOST"] = "testserver"
        graph = collection_page_graph(
            request,
            name="Properties",
            canonical_url="https://testserver/properties/",
            crumbs=[("Home", "https://testserver/"), ("Properties", None)],
            items=[("Skyline", "https://testserver/projects/skyline/")],
        )
        types = [node.get("@type") for node in graph["@graph"]]
        self.assertIn("CollectionPage", types)
        self.assertIn("ItemList", types)
        self.assertIn("BreadcrumbList", types)

    def test_project_schema_references_org_and_skips_duplicate_on_custom(self):
        request = self.factory.get(self.project.get_absolute_url())
        request.META["HTTP_HOST"] = "testserver"
        canonical = "https://testserver" + self.project.get_absolute_url()
        graph = project_graph(request, self.project, canonical_url=canonical)
        dumped = json.dumps(graph)
        self.assertIn("#listing", dumped)
        self.assertIn(organization_id(request), dumped)
        self.assertIn("BreadcrumbList", dumped)

        self.project.custom_schema_json = json.dumps(
            {"@type": "Apartment", "name": "Custom Only", "@id": canonical + "#custom"}
        )
        self.project.save(update_fields=["custom_schema_json"])
        graph2 = project_graph(request, self.project, canonical_url=canonical)
        types = [n.get("@type") for n in graph2["@graph"]]
        self.assertNotIn("Apartment", types)  # custom covers entity
        self.assertIn("BreadcrumbList", types)

    def test_project_rich_snippets_include_images_and_video(self):
        from realty.models import ProjectImage
        from realty.schema import video_object

        request = self.factory.get(self.project.get_absolute_url())
        request.META["HTTP_HOST"] = "testserver"
        canonical = "https://testserver" + self.project.get_absolute_url()
        self.project.video_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        self.project.save(update_fields=["video_url"])
        photos = [
            {"image": type("Img", (), {"url": "/media/a.jpg"})()},
            {"image": type("Img", (), {"url": "/media/b.jpg"})(), "caption": "Pool"},
        ]
        graph = project_graph(
            request,
            self.project,
            canonical_url=canonical,
            photos=photos,
            video_url=self.project.video_url,
            video_embed_url=self.project.video_embed_url,
        )
        types = [n.get("@type") for n in graph["@graph"]]
        self.assertIn("ImageGallery", types)
        self.assertIn("VideoObject", types)
        video = next(n for n in graph["@graph"] if n.get("@type") == "VideoObject")
        self.assertTrue(video.get("embedUrl") or video.get("contentUrl"))
        self.assertIsNotNone(
            video_object(name="t", content_url="https://youtu.be/abc", embed_url="https://www.youtube-nocookie.com/embed/abc")
        )

    def test_favicon_route_avoids_console_404(self):
        response = self.client.get("/favicon.ico")
        self.assertIn(response.status_code, {200, 301, 302})
        home = self.client.get(reverse("home"))
        self.assertContains(home, 'rel="icon"')
        self.assertTrue(home.headers.get("Permissions-Policy"))

    def test_sitemap_index_and_robots_and_redirect(self):
        index = self.client.get(reverse("sitemap"))
        self.assertEqual(index.status_code, 200)
        body = index.content.decode()
        self.assertIn("sitemap-projects.xml", body)
        self.assertIn("sitemap-images.xml", body)
        robots = self.client.get(reverse("robots"))
        self.assertIn("Sitemap:", robots.content.decode())
        self.assertIn("Disallow: /dashboard/", robots.content.decode())

        SEORedirect.objects.create(from_path="/old-skyline", to_url=self.project.get_absolute_url(), is_permanent=True)
        response = self.client.get("/old-skyline")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], self.project.get_absolute_url())

    def test_seo_score_and_manager_page(self):
        result = score_project(self.project)
        self.assertIn("score", result)
        self.assertGreaterEqual(result["score"], 0)
        from crm.roles import CONTENT_EDITOR, ensure_roles
        from crm.tests import make_user

        ensure_roles()
        editor = make_user("seoed", CONTENT_EDITOR)
        self.client.force_login(editor)
        session = self.client.session
        session["crm_mfa_verified"] = True
        session.save()
        page = self.client.get(reverse("crm:seo_manager"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Manual vs automatic")
        self.assertContains(page, "Canonical Generation")
        self.assertContains(page, "SEO score")
