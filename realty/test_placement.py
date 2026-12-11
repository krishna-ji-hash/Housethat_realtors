"""Website placement visibility, ordering and public feed behaviour."""

from decimal import Decimal

from django.contrib.auth.models import User
from django.http import QueryDict
from django.test import TestCase, override_settings
from django.urls import reverse

from crm.publishing import transition
from crm.roles import CONTENT_EDITOR, MANAGER, ensure_roles
from crm.tests import make_user

from .models import Builder, Location, Project, ProjectPlacement, SiteSection
from .listing import apply_filters, read_filters
from .placement import bust_placement_cache, ensure_placements, projects_for_section, projects_for_section_qs, sync_placements


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ProjectPlacementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_roles()
        cls.builder = Builder.objects.create(name="Place Builder", slug="place-builder", is_published=True)
        cls.location = Location.objects.create(name="Sector Place", slug="sector-place", city="Noida")
        SiteSection.ensure_defaults()

    def setUp(self):
        bust_placement_cache()
        self.editor = make_user("placer", CONTENT_EDITOR)
        self.manager = make_user("placemanager", MANAGER)

    def make_project(self, name="Live Place", **kwargs):
        data = dict(
            name=name,
            slug=name.lower().replace(" ", "-"),
            builder=self.builder,
            location=self.location,
            price_from=Decimal("10000000"),
            bhk="3 BHK",
            area_sqft=Decimal("1500"),
            description="Documented homes.",
            publication_status=Project.PUBLISHED,
            is_published=True,
        )
        data.update(kwargs)
        project = Project.objects.create(**data)
        sync_placements(project, {
            "home_featured": {"is_enabled": False, "priority": 100},
            "home_launches": {"is_enabled": False, "priority": 100},
            "home_catalog": {"is_enabled": True, "priority": 50},
            "properties": {"is_enabled": True, "priority": 50},
            "builder": {"is_enabled": True, "priority": 50},
            "sector": {"is_enabled": True, "priority": 50},
        })
        return project

    def test_draft_never_appears_even_with_placements_enabled(self):
        project = self.make_project("Draft Hidden", publication_status=Project.DRAFT, is_published=False)
        sync_placements(project, {key: {"is_enabled": True, "priority": 1} for key, _ in ProjectPlacement.SECTIONS})
        self.assertNotIn(project, projects_for_section("properties"))
        self.assertNotIn(project, projects_for_section("home_catalog"))
        self.assertEqual(self.client.get(project.get_absolute_url()).status_code, 404)

    def test_section_opt_out_and_priority_order(self):
        first = self.make_project("Alpha Place")
        second = self.make_project("Beta Place")
        sync_placements(first, {
            **{key: {"is_enabled": True, "priority": 20} for key, _ in ProjectPlacement.SECTIONS},
            "home_featured": {"is_enabled": True, "priority": 20},
        })
        sync_placements(second, {
            **{key: {"is_enabled": True, "priority": 5} for key, _ in ProjectPlacement.SECTIONS},
            "home_featured": {"is_enabled": True, "priority": 5},
        })
        ProjectPlacement.objects.filter(project=first, section="properties").update(is_enabled=False)
        bust_placement_cache()

        featured = projects_for_section("home_featured")
        self.assertEqual([p.name for p in featured[:2]], ["Beta Place", "Alpha Place"])
        listing = projects_for_section("properties")
        self.assertIn(second, listing)
        self.assertNotIn(first, listing)

    def test_publish_permission_and_cache_refresh(self):
        project = self.make_project("Soon Live", publication_status=Project.PENDING, is_published=False)
        sync_placements(project, {key: {"is_enabled": True, "priority": 1} for key, _ in ProjectPlacement.SECTIONS})
        self.assertNotIn(project, projects_for_section("home_catalog"))

        with self.assertRaises(PermissionError):
            transition(project, "publish", self.editor)
        project.image = "projects/covers/x.jpg"
        project.save(update_fields=["image"])
        transition(project, "publish", self.manager)
        project.refresh_from_db()
        self.assertEqual(project.publication_status, Project.PUBLISHED)
        self.assertIn(project, projects_for_section("home_catalog"))

    def test_projects_feed_respects_catalog_placement(self):
        shown = self.make_project("Feed Yes")
        hidden = self.make_project("Feed No")
        ProjectPlacement.objects.filter(project=hidden, section="home_catalog").update(is_enabled=False)
        bust_placement_cache()
        response = self.client.get(reverse("projects_feed"))
        self.assertEqual(response.status_code, 200)
        html = response.json()["html"]
        self.assertIn("Feed Yes", html)
        self.assertNotIn("Feed No", html)

    def test_homepage_section_can_be_disabled(self):
        self.make_project("Home Card", featured=True)
        ProjectPlacement.objects.filter(section="home_featured").update(is_enabled=True)
        SiteSection.objects.filter(key="home_featured").update(is_enabled=False)
        bust_placement_cache()
        html = self.client.get(reverse("home")).content.decode()
        self.assertNotIn('id="projects"', html)
        SiteSection.objects.filter(key="home_featured").update(is_enabled=True)
        bust_placement_cache()
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn('id="projects"', html)
        self.assertIn("Home Card", html)

    def test_featured_slot_only_checked_projects(self):
        shown = self.make_project("Feat Yes")
        hidden = self.make_project("Feat No")
        sync_placements(shown, {
            **{key: {"is_enabled": True, "priority": 20} for key, _ in ProjectPlacement.SECTIONS},
            "home_featured": {"is_enabled": True, "priority": 1},
        })
        sync_placements(hidden, {
            **{key: {"is_enabled": True, "priority": 20} for key, _ in ProjectPlacement.SECTIONS},
            "home_featured": {"is_enabled": False, "priority": 1},
        })
        bust_placement_cache()
        featured = projects_for_section("home_featured")
        self.assertEqual([p.name for p in featured], ["Feat Yes"])
        response = self.client.get(reverse("home"))
        self.assertEqual([p.name for p in response.context["featured"]], ["Feat Yes"])
        self.assertContains(response, "Feat Yes")

    def test_new_launch_slot_only_checked_projects(self):
        shown = self.make_project("Launch Yes", status="construction")
        hidden = self.make_project("Launch No", status="new")
        sync_placements(shown, {
            **{key: {"is_enabled": False, "priority": 50} for key, _ in ProjectPlacement.SECTIONS},
            "home_launches": {"is_enabled": True, "priority": 1},
            "properties": {"is_enabled": True, "priority": 50},
        })
        sync_placements(hidden, {
            **{key: {"is_enabled": True, "priority": 50} for key, _ in ProjectPlacement.SECTIONS},
            "home_launches": {"is_enabled": False, "priority": 1},
        })
        bust_placement_cache()
        launches = projects_for_section("home_launches")
        self.assertIn(shown, launches)
        self.assertNotIn(hidden, launches)

    def test_builder_and_sector_slots(self):
        shown = self.make_project("Slot Yes")
        hidden = self.make_project("Slot No")
        sync_placements(shown, {
            **{key: {"is_enabled": True, "priority": 10} for key, _ in ProjectPlacement.SECTIONS},
        })
        sync_placements(hidden, {
            **{key: {"is_enabled": True, "priority": 10} for key, _ in ProjectPlacement.SECTIONS},
            "builder": {"is_enabled": False, "priority": 10},
            "sector": {"is_enabled": False, "priority": 10},
        })
        bust_placement_cache()
        self.assertIn(shown, projects_for_section("builder", builder=self.builder))
        self.assertNotIn(hidden, projects_for_section("builder", builder=self.builder))
        self.assertIn(shown, projects_for_section("sector", location=self.location))
        self.assertNotIn(hidden, projects_for_section("sector", location=self.location))

    def test_ensure_placements_creates_default_rows(self):
        project = Project.objects.create(
            name="Bare Place",
            slug="bare-place",
            builder=self.builder,
            location=self.location,
            price_from=Decimal("5000000"),
            bhk="2 BHK",
            area_sqft=Decimal("1100"),
            description="Homes.",
            status="new",
            publication_status=Project.DRAFT,
            is_published=False,
        )
        self.assertEqual(project.placements.count(), 0)
        ensure_placements(project)
        keys = set(project.placements.values_list("section", flat=True))
        self.assertEqual(keys, {key for key, _ in ProjectPlacement.SECTIONS})
        launches = project.placements.get(section="home_launches")
        self.assertTrue(launches.is_enabled)

    def test_listing_default_sort_keeps_placement_priority(self):
        first = self.make_project("List First")
        second = self.make_project("List Second")
        sync_placements(first, {
            **{key: {"is_enabled": True, "priority": 40} for key, _ in ProjectPlacement.SECTIONS},
            "properties": {"is_enabled": True, "priority": 40},
        })
        sync_placements(second, {
            **{key: {"is_enabled": True, "priority": 10} for key, _ in ProjectPlacement.SECTIONS},
            "properties": {"is_enabled": True, "priority": 10},
        })
        bust_placement_cache()
        state = read_filters(QueryDict(""))
        self.assertEqual(state["sort"], "placement")
        results = list(apply_filters(projects_for_section_qs("properties"), state)[:2])
        self.assertEqual([p.name for p in results], ["List Second", "List First"])

    def test_homepage_swipe_follows_catalog_priority(self):
        early = self.make_project("Swipe Early")
        late = self.make_project("Swipe Late")
        hidden = self.make_project("Swipe Hidden")
        sync_placements(early, {
            **{key: {"is_enabled": True, "priority": 80} for key, _ in ProjectPlacement.SECTIONS},
            "home_catalog": {"is_enabled": True, "priority": 5},
        })
        sync_placements(late, {
            **{key: {"is_enabled": True, "priority": 80} for key, _ in ProjectPlacement.SECTIONS},
            "home_catalog": {"is_enabled": True, "priority": 50},
        })
        sync_placements(hidden, {
            **{key: {"is_enabled": True, "priority": 80} for key, _ in ProjectPlacement.SECTIONS},
            "home_catalog": {"is_enabled": False, "priority": 1},
        })
        bust_placement_cache()
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        swipe = list(response.context["swipe_projects"])
        names = [p.name for p in swipe]
        self.assertLess(names.index("Swipe Early"), names.index("Swipe Late"))
        self.assertNotIn("Swipe Hidden", names)

    def test_home_locations_section_can_be_disabled(self):
        SiteSection.objects.filter(key="home_locations").update(is_enabled=False)
        html = self.client.get(reverse("home")).content.decode()
        self.assertNotIn('id="locations"', html)
        SiteSection.objects.filter(key="home_locations").update(is_enabled=True)
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn('id="locations"', html)

    def test_explore_by_location_only_shows_featured(self):
        good = Location.objects.create(
            name="Sector 137", slug="sector-137", city="Noida", is_featured=True, display_order=5,
        )
        Location.objects.create(
            name="Junk Placeholder Loc", slug="junk-placeholder-loc", city="Noida",
            is_featured=False, display_order=1,
        )
        response = self.client.get(reverse("home"))
        names = [loc.name for loc in response.context["locations"]]
        self.assertIn(good.name, names)
        self.assertNotIn("Junk Placeholder Loc", names)

    def test_homepage_marketing_cms_copy_and_section_toggle(self):
        from .models import SiteSetting

        SiteSection.ensure_defaults()
        SiteSection.objects.filter(key="home_all_projects").update(
            eyebrow="CMS Eyebrow All",
            title="CMS All Projects Title",
            body="CMS all projects body copy.",
            link_label="CMS View All ↗",
            is_enabled=True,
        )
        SiteSection.objects.filter(key="home_brief_swipe").update(title="CMS Swipe Step")
        SiteSection.objects.filter(key="home_tools_panel").update(
            eyebrow="CMS Tools Eyebrow",
            title="CMS Tools Panel Title",
        )
        SiteSection.objects.filter(key="home_metrics").update(is_enabled=True)
        settings_row = SiteSetting.load()
        settings_row.metric_label_years = "CMS Years Label"
        settings_row.save(update_fields=["metric_label_years"])

        # Need launches content + section on for All Projects block
        launch = self.make_project("CMS Launch Home")
        sync_placements(launch, {
            **{key: {"is_enabled": True, "priority": 40} for key, _ in ProjectPlacement.SECTIONS},
            "home_launches": {"is_enabled": True, "priority": 1},
        })
        SiteSection.objects.filter(key="home_launches").update(is_enabled=True)
        bust_placement_cache()

        html = self.client.get(reverse("home")).content.decode()
        self.assertIn("CMS Eyebrow All", html)
        self.assertIn("CMS All Projects Title", html)
        self.assertIn("CMS all projects body copy.", html)
        self.assertIn("CMS View All ↗", html)
        self.assertIn("CMS Swipe Step", html)
        self.assertIn("CMS Tools Eyebrow", html)
        self.assertIn("CMS Tools Panel Title", html)
        self.assertIn("CMS Years Label", html)

        SiteSection.objects.filter(key="home_brief").update(is_enabled=False)
        SiteSection.objects.filter(key="home_metrics").update(is_enabled=False)
        html = self.client.get(reverse("home")).content.decode()
        self.assertNotIn('id="brief"', html)
        self.assertNotIn('id="credibility"', html)
        SiteSection.objects.filter(key="home_brief").update(is_enabled=True)
        SiteSection.objects.filter(key="home_metrics").update(is_enabled=True)
