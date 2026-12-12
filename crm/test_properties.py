import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from realty.models import FloorPlan, Lead, Project, ProjectImage, ProjectPlacement, ProjectStatusChange

from .forms import ProjectForm
from .models import AuditLog, LeadNote, Notification, SiteVisit
from .tests import CRMTestCase


def png(name="photo.png", size=(640, 400), color="navy"):
    from PIL import Image

    buffer = BytesIO()
    Image.new("RGB", size, color).save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


class MediaTestCase(CRMTestCase):
    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=self.media)
        override.enable()
        self.addCleanup(override.disable)

    def form_data(self, project=None, **overrides):
        form = ProjectForm(instance=project or Project(area_sqft=0), can_verify=True)
        data = {}
        for name, field in form.fields.items():
            value = form.initial.get(name, field.initial)
            if value in (None, "") or name == "brochure":
                continue
            data[name] = getattr(value, "pk", value)
        data.update({"spec-TOTAL_FORMS": "0", "spec-INITIAL_FORMS": "0", "spec-MIN_NUM_FORMS": "0", "spec-MAX_NUM_FORMS": "30"})
        data.update({"faqs-TOTAL_FORMS": "0", "faqs-INITIAL_FORMS": "0", "faqs-MIN_NUM_FORMS": "0", "faqs-MAX_NUM_FORMS": "10"})
        data.update(overrides)
        return data

    def new_property(self, **overrides):
        gallery = overrides.pop("gallery_images", None)
        gallery_category = overrides.pop("gallery_category", "gallery")
        amenities = overrides.pop("amenities", None)
        description = overrides.pop("description", "Three bedroom homes.")
        brochure = overrides.pop("brochure", None)
        extra_basic = {
            key: overrides.pop(key)
            for key in ("rera_number", "rera_verified_at", "verified_at", "rate_basis", "price_per_sqft", "availability")
            if key in overrides
        }
        values = dict(
            name="Skyline Residency",
            builder=self.builder.name,
            location=f"{self.location.name}, {self.location.city}",
            property_type="apartment",
            category="buy",
            status="construction",
            bhk="3 BHK",
            area_sqft="1650",
            price_from="15500000",
        )
        values.update(overrides)
        response = self.client.post(reverse("crm:project_create"), self.form_data(**values))
        project = Project.objects.filter(name=values["name"]).first()
        if project is None:
            return response
        edit = reverse("crm:project_edit", args=[project.slug])
        if extra_basic:
            response = self.client.post(
                f"{edit}?section=basic",
                self.form_data(project, section="basic", **extra_basic),
            )
            project.refresh_from_db()
            if response.status_code != 302:
                return response
        if description:
            self.client.post(f"{edit}?section=description", {
                "section": "description", "short_description": "", "description": description, "highlights": "",
            })
        if gallery is not None:
            data = {
                "section": "images",
                "image_alt": project.image_alt or "",
                "gallery_category": gallery_category,
                "gallery_images": gallery,
            }
            response = self.client.post(f"{edit}?section=images", data)
            if response.status_code != 302:
                return response
        if amenities:
            self.client.post(f"{edit}?section=amenities", {"section": "amenities", "amenities": amenities})
        if brochure is not None:
            response = self.client.post(
                f"{edit}?section=media",
                {"section": "media", "video_url": "", "brochure": brochure},
            )
        return response

    def complete(self, project):
        project.bhk, project.area_sqft, project.description = "3 BHK", Decimal("1500"), "Recorded description."
        project.image = png("cover.png")
        project.save()
        return project


class PropertyEditorTests(MediaTestCase):
    def test_editor_creates_draft_with_images_and_it_stays_hidden(self):
        self.login(self.editor)
        response = self.new_property(gallery_images=[png("a.png"), png("b.png", color="teal")], amenities=["pool", "gym"])
        project = Project.objects.get(name="Skyline Residency")
        self.assertEqual(response.status_code, 302)
        self.assertIn(f"/dashboard/projects/{project.slug}/", response.url)
        self.assertEqual(project.publication_status, Project.DRAFT)
        self.assertFalse(project.is_published)
        project.refresh_from_db()
        self.assertTrue(project.image.name.startswith("projects/covers/"))
        self.assertEqual(project.gallery.count(), 1)
        self.assertEqual(set(project.project_amenities.values_list("kind", flat=True)), {"pool", "gym"})
        self.assertTrue(ProjectStatusChange.objects.filter(project=project, to_status=Project.DRAFT, changed_by=self.editor).exists())
        self.assertEqual(project.placements.count(), len(ProjectPlacement.SECTIONS))
        self.client.logout()
        self.assertEqual(self.client.get(project.get_absolute_url()).status_code, 404)
        self.assertNotContains(self.client.get(reverse("listing")), "Skyline Residency")

    def test_display_settings_save_and_list_filters(self):
        self.login(self.editor)
        project = self.complete(self.project)
        edit = reverse("crm:project_edit", args=[project.slug])
        payload = {"section": "display"}
        for key, _label in ProjectPlacement.SECTIONS:
            if key == "home_featured":
                payload[f"place_{key}"] = "1"
                payload[f"place_{key}_priority"] = "7"
            else:
                payload[f"place_{key}_priority"] = "100"
        response = self.client.post(f"{edit}?section=display", payload)
        self.assertEqual(response.status_code, 302)
        project.refresh_from_db()
        featured = project.placements.get(section="home_featured")
        self.assertTrue(featured.is_enabled)
        self.assertEqual(featured.priority, 7)
        self.assertTrue(project.featured)
        catalog = project.placements.get(section="home_catalog")
        self.assertFalse(catalog.is_enabled)

        list_html = self.client.get(reverse("crm:project_list")).content.decode()
        self.assertIn("Website slot", list_html)
        self.assertIn("Construction", list_html)
        filtered = self.client.get(reverse("crm:project_list") + "?placement=home_featured&featured=1")
        self.assertContains(filtered, project.name)
        hidden = self.client.get(reverse("crm:project_list") + "?placement=home_catalog")
        self.assertNotContains(hidden, project.name)

    def test_editor_page_renders_with_reference_sections(self):
        self.login(self.manager)
        html = self.client.get(reverse("crm:project_edit", args=[self.project.slug])).content.decode()
        for text in (
            "Overview", "Details", "Price &amp; Plans", "Amenities", "Gallery",
            "Location", "Builder", "Specifications", "Publish", "Website → Details", "Save Details",
        ):
            self.assertIn(text, html)
        self.assertIn("pe-tabs", html)
        desc = self.client.get(reverse("crm:project_edit", args=[self.project.slug]) + "?section=description").content.decode()
        self.assertIn("Website → Overview", desc)
        self.assertIn("Project Overview (full text)", desc)
        self.assertIn("Price &amp; Plans", desc)  # next nav
        builder = self.client.get(reverse("crm:project_edit", args=[self.project.slug]) + "?section=builder").content.decode()
        self.assertIn("About the builder", builder)
        self.assertIn("Edit builder profile", builder)
        display = self.client.get(reverse("crm:project_edit", args=[self.project.slug]) + "?section=display").content.decode()
        self.assertIn("Website Display Settings", display)
        self.assertIn("Featured Projects", display)
        self.assertIn("Catalog &amp; shortlist swipe", display)
        self.assertIn("pe-place__group-title", display)
        self.assertIn("place_home_featured", display)
        create = self.client.get(reverse("crm:project_create")).content.decode()
        self.assertIn("Step 1 of 4 — Details", create)
        self.assertIn("Save Details → continue", create)
        self.assertNotIn("Website Display Settings", create)
        # Create page tabs are clickable — section opens without locking.
        self.assertIn('href="/dashboard/projects/new/?section=amenities"', create)
        amenities = self.client.get(reverse("crm:project_create") + "?section=amenities").content.decode()
        self.assertIn("Website → Amenities", amenities)
        self.assertIn('href="/dashboard/projects/new/?section=basic"', amenities)
        gallery = self.client.get(reverse("crm:project_create") + "?section=images").content.decode()
        self.assertIn("Website → Gallery", gallery)
        self.assertIn("details", gallery.lower())
        self.assertIn("save", gallery.lower())

    def test_seo_section_renders_saves_and_resolves_fallbacks(self):
        self.login(self.editor)
        project = self.complete(self.project)
        edit = reverse("crm:project_edit", args=[project.slug])
        html = self.client.get(f"{edit}?section=seo").content.decode()
        for text in (
            "SEO Manager", "SEO Title", "Meta Description", "Focus Keyword", "Secondary Keywords",
            "SEO Slug", "Canonical URL", "Robots Index", "Link Following",
            "Manual — search", "Manual — Open Graph", "Manual — FAQs", "Open Graph Title", "OG Image",
            "Enable automatic schema", "Automatic overrides", "Save SEO Settings",
        ):
            self.assertIn(text, html)
        response = self.client.post(f"{edit}?section=seo", {
            "section": "seo",
            "seo_title": "Skyline SEO Title",
            "seo_description": "Skyline meta description for search.",
            "focus_keyword": "3 BHK Noida",
            "secondary_keywords": "Sector flats\nNew launch",
            "seo_keywords": "",
            "seo_excerpt": "",
            "slug": project.slug,
            "canonical_url": "",
            "robots_index": "index",
            "robots_follow": "follow",
            "max_image_preview": "",
            "max_snippet": "",
            "max_video_preview": "",
            "meta_author": "",
            "meta_publisher": "",
            "meta_language": "",
            "breadcrumb_title": "",
            "breadcrumb_parent": "",
            "seo_h1": "Skyline Homes H1",
            "image_alt": "Tower dusk",
            "og_title": "",
            "og_description": "",
            "twitter_card": "summary_large_image",
            "schema_type": "",
            "custom_schema_json": "",
            "redirect_url": "",
            "seo_last_modified": "",
            "faqs-TOTAL_FORMS": "0",
            "faqs-INITIAL_FORMS": "0",
            "faqs-MIN_NUM_FORMS": "0",
            "faqs-MAX_NUM_FORMS": "10",
        })
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context.get("form") and response.context["form"].errors)
        project.refresh_from_db()
        self.assertEqual(project.focus_keyword, "3 BHK Noida")
        self.assertEqual(project.robots_index, "index")
        self.assertEqual(project.seo_h1, "Skyline Homes H1")
        self.assertEqual(project.resolved_og_title(), "Skyline SEO Title")
        self.assertEqual(project.resolved_schema_type(), "Apartment")
        self.assertEqual(
            project.resolved_meta_robots(),
            "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1",
        )
        self.assertEqual(project.resolved_seo_keywords(), "3 BHK Noida, Sector flats, New launch")
        self.assertEqual(project.resolved_h1(), "Skyline Homes H1")
        self.assertEqual(project.resolved_meta_language(), "en-IN")
        blank = Project(name="Fallback Tower", property_type="villa", publication_status=Project.DRAFT)
        self.assertEqual(blank.resolved_og_title(), "Fallback Tower")
        self.assertIn("noindex, follow", blank.resolved_meta_robots())
        self.assertEqual(blank.resolved_schema_type(), "House")

    def test_rera_cannot_be_verified_by_editor(self):
        self.login(self.editor)
        self.new_property(rera_number="UPRERAPRJ1234", rera_verified_at="2026-01-01", verified_at="2026-01-01")
        project = Project.objects.get(name="Skyline Residency")
        self.assertEqual(project.rera_number, "UPRERAPRJ1234")
        self.assertIsNone(project.rera_verified_at)
        self.assertIsNone(project.verified_at)

    def test_price_per_sqft_is_calculated_only_with_a_clear_basis(self):
        self.login(self.editor)
        self.new_property(rate_basis="super", price_per_sqft="1")
        self.assertEqual(Project.objects.get(name="Skyline Residency").price_per_sqft, Decimal("9393.94"))
        # Missing carpet area: still saves; rate is calculated later when area is filled.
        response = self.new_property(name="Carpet Basis", rate_basis="carpet")
        self.assertEqual(response.status_code, 302)
        carpet = Project.objects.get(name="Carpet Basis")
        self.assertEqual(carpet.rate_basis, "carpet")
        self.assertIsNone(carpet.price_per_sqft)
        self.new_property(name="Manual Rate", price_per_sqft="9100")
        self.assertEqual(Project.objects.get(name="Manual Rate").price_per_sqft, Decimal("9100"))

    def test_invalid_numbers_are_rejected(self):
        self.login(self.editor)
        response = self.new_property(price_from="0", carpet_area_sqft="2000")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Project.objects.filter(name="Skyline Residency").exists())
        form = response.context["form"]
        self.assertIn("price_from", form.errors)
        created = self.new_property(name="Area Check", price_from="1000000")
        self.assertEqual(created.status_code, 302)
        project = Project.objects.get(name="Area Check")
        edit = reverse("crm:project_edit", args=[project.slug])
        bad_carpet = self.client.post(
            f"{edit}?section=basic",
            self.form_data(project, section="basic", carpet_area_sqft="-5", price_from="1000000"),
        )
        self.assertEqual(bad_carpet.status_code, 200)
        self.assertIn("carpet_area_sqft", bad_carpet.context["form"].errors)

    def test_fake_and_oversized_uploads_are_rejected(self):
        self.login(self.editor)
        fake = SimpleUploadedFile("evil.png", b"<?php system($_GET['c']); ?>", content_type="image/png")
        response = self.new_property(gallery_images=[fake])
        self.assertEqual(response.status_code, 200)
        project = Project.objects.get(name="Skyline Residency")
        self.assertFalse(bool(project.image))
        self.assertEqual(project.gallery.count(), 0)
        self.assertTrue(response.context["uploads"].errors)
        script = SimpleUploadedFile("shell.html", png().read(), content_type="text/html")
        response = self.new_property(name="Script Upload", gallery_images=[script])
        self.assertEqual(response.status_code, 200)
        bad = Project.objects.get(name="Script Upload")
        self.assertEqual(bad.gallery.count(), 0)
        self.assertFalse(bool(bad.image))
        with override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=None):
            from crm import uploads

            big = SimpleUploadedFile("big.png", png().read(), content_type="image/png")
            big.size = uploads.MAX_IMAGE_BYTES + 1
            with self.assertRaises(Exception):
                uploads.validate_image(big)

    def test_brochure_must_be_a_real_pdf(self):
        self.login(self.editor)
        response = self.new_property(brochure=SimpleUploadedFile("brochure.pdf", b"MZ not a pdf", content_type="application/pdf"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("brochure", response.context["form"].errors)
        self.assertFalse(Project.objects.get(name="Skyline Residency").brochure)

    def test_gallery_cover_order_and_delete(self):
        self.login(self.editor)
        project = self.complete(self.project)
        first = ProjectImage.objects.create(project=project, image=png("one.png"), display_order=1)
        second = ProjectImage.objects.create(project=project, image=png("two.png"), display_order=2)
        old_cover = project.image.name

        self.client.post(reverse("crm:project_image_move", args=[project.pk, second.pk]), {"direction": "up"})
        self.assertEqual(list(project.gallery.values_list("pk", flat=True)), [second.pk, first.pk])

        self.client.post(reverse("crm:project_image_cover", args=[project.pk, first.pk]))
        project.refresh_from_db()
        first.refresh_from_db()
        self.assertTrue(project.image.name.endswith("one.png"))
        self.assertEqual(first.image.name, old_cover)

        self.client.post(reverse("crm:project_image_delete", args=[project.pk, 0]))
        project.refresh_from_db()
        self.assertEqual(project.image.name, second.image.name)
        self.assertEqual(project.gallery.count(), 1)

    def test_gallery_category_upload_and_delete_all(self):
        self.login(self.editor)
        project = self.complete(self.project)
        edit = reverse("crm:project_edit", args=[project.slug])
        response = self.client.post(
            f"{edit}?section=images",
            {
                "section": "images",
                "image_alt": project.image_alt or "",
                "gallery_category": "garden",
                "gallery_images": [png("garden-a.png"), png("garden-b.png", color="teal")],
            },
        )
        self.assertEqual(response.status_code, 302)
        cats = list(project.gallery.order_by("display_order").values_list("category", flat=True))
        self.assertEqual(cats, ["garden", "garden"])

        response = self.client.post(
            f"{edit}?section=images",
            {"section": "images", "image_alt": "", "gallery_images": [png("no-cat.png")]},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("gallery_category", response.context["uploads"].errors)

        project.publication_status = Project.DRAFT
        project.is_published = False
        project.save(update_fields=["publication_status", "is_published"])
        response = self.client.post(reverse("crm:project_images_delete_all", args=[project.pk]))
        self.assertEqual(response.status_code, 302)
        project.refresh_from_db()
        self.assertFalse(bool(project.image))
        self.assertEqual(project.gallery.count(), 0)

        published = self.complete(Project.objects.create(
            name="Live Gallery", slug="live-gallery-x", builder=self.builder, location=self.location,
            price_from=Decimal("1000000"), bhk="2 BHK", area_sqft=Decimal("900"), description="Live",
            publication_status=Project.PUBLISHED, is_published=True,
        ))
        self.client.post(reverse("crm:project_images_delete_all", args=[published.pk]))
        published.refresh_from_db()
        self.assertTrue(bool(published.image))

    def test_live_property_keeps_at_least_one_image(self):
        project = self.complete(self.project)
        self.login(self.editor)
        self.client.post(reverse("crm:project_image_delete", args=[project.pk, 0]))
        project.refresh_from_db()
        self.assertTrue(project.image)

    def test_floor_plan_add_and_remove(self):
        self.login(self.editor)
        url = reverse("crm:floorplan_add", args=[self.project.pk])
        self.client.post(url, {"fp-configuration": "3 BHK", "fp-title": "Type A", "fp-super_area_sqft": "1650",
                               "fp-carpet_area_sqft": "1100", "fp-image": png("plan.png")})
        plan = FloorPlan.objects.get(project=self.project)
        self.assertEqual(plan.super_area_sqft, Decimal("1650"))
        response = self.client.post(url, {"fp-configuration": "4 BHK", "fp-super_area_sqft": "1000", "fp-carpet_area_sqft": "1500"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(FloorPlan.objects.count(), 1)
        # Failed POST must not leave the browser on the POST-only URL (relative ?section= tabs → 405).
        get_blocked = self.client.get(url + "?section=amenities")
        self.assertEqual(get_blocked.status_code, 302)
        self.assertIn("section=floorplans", get_blocked["Location"])
        self.client.post(reverse("crm:floorplan_delete", args=[self.project.pk, plan.pk]))
        self.assertFalse(FloorPlan.objects.exists())

    def test_edit_updates_fields_amenities_and_alt_text(self):
        project = self.complete(self.project)
        photo = ProjectImage.objects.create(project=project, image=png("one.png"))
        self.login(self.editor)
        edit = reverse("crm:project_edit", args=[project.slug])
        basic = self.form_data(project, name="Acme Heights Phase 2", section="basic")
        response = self.client.post(f"{edit}?section=basic", basic)
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["form"].errors)
        response = self.client.post(f"{edit}?section=amenities", {"section": "amenities", "amenities": ["clubhouse"]})
        self.assertEqual(response.status_code, 302)
        response = self.client.post(
            f"{edit}?section=images",
            {"section": "images", "image_alt": project.image_alt or "", f"alt_{photo.pk}": "Tower at dusk"},
        )
        self.assertEqual(response.status_code, 302)
        project.refresh_from_db()
        photo.refresh_from_db()
        self.assertEqual(project.name, "Acme Heights Phase 2")
        self.assertEqual(list(project.project_amenities.values_list("kind", flat=True)), ["clubhouse"])
        self.assertEqual(photo.alt_text, "Tower at dusk")
        self.assertTrue(AuditLog.objects.filter(action="project.updated", target_id=str(project.pk)).exists())

    def test_delete_removes_property_from_dashboard_and_website(self):
        self.login(self.editor)
        response = self.new_property(gallery_images=[png("gone.png"), png("extra.png", color="teal")], name="Delete Me Tower")
        project = Project.objects.get(name="Delete Me Tower")
        self.assertEqual(response.status_code, 302)
        self.assertIn(f"/dashboard/projects/{project.slug}/", response.url)
        slug = project.slug
        gallery_name = project.gallery.get().image.name

        list_html = self.client.get(reverse("crm:project_list")).content.decode()
        self.assertIn("Delete", list_html)
        self.assertIn(reverse("crm:project_delete", args=[project.pk]), list_html)

        response = self.client.post(reverse("crm:project_delete", args=[project.pk]))
        self.assertRedirects(response, reverse("crm:project_list"), fetch_redirect_response=False)
        self.assertFalse(Project.objects.filter(pk=project.pk).exists())
        self.assertFalse(ProjectImage.objects.filter(image=gallery_name).exists())
        self.assertEqual(self.client.get(reverse("project_detail", args=[slug])).status_code, 404)
        self.assertTrue(AuditLog.objects.filter(action="project.deleted", summary__contains="Delete Me Tower").exists())

        self.login(self.agent)
        self.assertEqual(self.client.post(reverse("crm:project_delete", args=[self.project.pk])).status_code, 403)


class PublicationWorkflowTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.draft = Project.objects.create(
            name="Draft Towers", slug="draft-towers", builder=self.builder, location=self.location,
            price_from=Decimal("9000000"), publication_status=Project.DRAFT,
        )

    def act(self, user, action, project=None, note=""):
        self.login(user)
        return self.client.post(reverse("crm:project_status", args=[(project or self.draft).pk]), {"action": action, "note": note})

    def test_full_workflow_with_history(self):
        self.act(self.editor, "submit")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.publication_status, Project.PENDING)
        self.assertEqual(self.client.get(self.draft.get_absolute_url()).status_code, 404)

        self.assertEqual(self.act(self.editor, "publish").status_code, 403)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.publication_status, Project.PENDING)

        self.act(self.manager, "publish")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.publication_status, Project.PENDING, "incomplete listing must not go live")

        self.complete(self.draft)
        self.act(self.manager, "publish", note="Checked with developer")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.publication_status, Project.PUBLISHED)
        self.assertTrue(self.draft.is_published)
        self.assertEqual(self.draft.status_changed_by, self.manager)
        self.assertIsNotNone(self.draft.status_changed_at)
        self.client.logout()
        self.assertEqual(self.client.get(self.draft.get_absolute_url()).status_code, 200)
        self.assertContains(self.client.get(reverse("listing")), "Draft Towers")

        self.act(self.manager, "unpublish")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.publication_status, Project.DRAFT)
        self.client.logout()
        self.assertEqual(self.client.get(self.draft.get_absolute_url()).status_code, 404)

        history = list(ProjectStatusChange.objects.filter(project=self.draft).values_list("to_status", "changed_by__username"))
        self.assertEqual(history[:3], [("draft", "maya"), ("published", "maya"), ("pending", "esha")])

    def test_reviewer_notified_on_submit(self):
        self.act(self.editor, "submit")
        self.assertTrue(Notification.objects.filter(recipient=self.manager, category="project_review").exists())

    def test_invalid_transition_is_refused(self):
        self.act(self.manager, "unpublish")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.publication_status, Project.DRAFT)

    def test_archive_and_restore(self):
        self.act(self.editor, "archive")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.publication_status, Project.ARCHIVED)
        self.assertIsNotNone(self.draft.archived_at)
        self.act(self.editor, "restore")
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.publication_status, Project.DRAFT)
        self.assertIsNone(self.draft.archived_at)

    def test_sales_agent_cannot_change_status(self):
        self.assertEqual(self.act(self.agent, "submit").status_code, 403)

    def test_live_property_cannot_lose_required_fields(self):
        project = self.complete(self.project)
        self.login(self.editor)
        edit = reverse("crm:project_edit", args=[project.slug])
        response = self.client.post(f"{edit}?section=description", {
            "section": "description",
            "short_description": project.short_description or "",
            "description": "",
            "highlights": "",
        })
        self.assertEqual(response.status_code, 200)
        project.refresh_from_db()
        self.assertEqual(project.description, "Recorded description.")

    def test_staff_preview_but_not_public(self):
        url = self.draft.get_absolute_url() + "?preview=1"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.login(self.agent)
        self.assertEqual(self.client.get(url).status_code, 404, "sales agents do not need draft previews")
        self.login(self.editor)
        response = self.client.get(url)
        self.assertContains(response, "Preview — not public")
        self.assertContains(response, 'content="noindex, nofollow"')

    def test_status_sync_with_legacy_flags(self):
        legacy = Project.objects.create(name="Legacy", slug="legacy", builder=self.builder, location=self.location,
                                        price_from=1, is_published=False)
        self.assertEqual(legacy.publication_status, Project.DRAFT)
        legacy.archived_at = timezone.now()
        legacy.save()
        self.assertEqual(legacy.publication_status, Project.ARCHIVED)
        self.assertFalse(Project.objects.public().filter(pk=legacy.pk).exists())

    def test_sidebar_counts_pending(self):
        self.draft.publication_status = Project.PENDING
        self.draft.save()
        self.login(self.manager)
        self.assertContains(self.client.get(reverse("crm:dashboard")), "d-nav__count is-alert")
        response = self.client.get(reverse("crm:project_list") + "?status=pending")
        self.assertContains(response, "Draft Towers")
        self.assertNotContains(response, "Acme Heights")


@override_settings(CRM_AUTO_ASSIGN_LEADS=True)
class LeadIntakeTests(CRMTestCase):
    def enquire(self, phone="9000000001", project=None, **extra):
        data = {"name": "Kavya", "phone": phone, "consent": "on", "intent": "inquiry", "source": "Property page"}
        if project:
            data["project"] = project.pk
        data.update(extra)
        return self.client.post(reverse("inquiry"), data)

    def test_new_enquiry_is_linked_assigned_and_logged(self):
        Lead.objects.create(name="Second", phone="9800000002", assigned_to=self.agent)
        with self.captureOnCommitCallbacks(execute=True):
            self.enquire(project=self.project, interest="3 BHK")
        lead = Lead.objects.get(phone="9000000001")
        self.assertEqual(lead.project, self.project)
        self.assertEqual(lead.interested_configuration, "3 BHK")
        self.assertEqual(lead.assigned_to, self.other_agent, "agent with fewer open leads gets it")
        self.assertIsNotNone(lead.last_activity_at)
        self.assertTrue(AuditLog.objects.filter(action="lead.assigned", target_id=str(lead.pk)).exists())
        self.assertTrue(Notification.objects.filter(recipient=self.other_agent, category="lead_new").exists())
        self.assertTrue(Notification.objects.filter(recipient=self.manager, category="lead_new").exists())
        self.assertFalse(Notification.objects.filter(recipient=self.agent, category="lead_new").exists())

    def test_repeat_enquiry_becomes_a_note_not_a_new_lead(self):
        self.enquire(project=self.project)
        self.enquire(project=self.project, message="Please call after 6", email="k@example.com")
        self.assertEqual(Lead.objects.filter(phone="9000000001").count(), 1)
        lead = Lead.objects.get(phone="9000000001")
        self.assertEqual(lead.email, "k@example.com")
        note = LeadNote.objects.get(lead=lead)
        self.assertEqual(note.kind, "enquiry")
        self.assertIn("Please call after 6", note.body)

    def test_different_property_or_closed_lead_creates_a_new_lead(self):
        other = Project.objects.create(name="Other", slug="other", builder=self.builder, location=self.location, price_from=1)
        self.enquire(project=self.project)
        self.enquire(project=other)
        self.assertEqual(Lead.objects.filter(phone="9000000001").count(), 2)
        Lead.objects.filter(phone="9000000001", project=self.project).update(stage="lost")
        self.enquire(project=self.project)
        self.assertEqual(Lead.objects.filter(phone="9000000001").count(), 3)

    def test_old_enquiry_outside_window_creates_a_new_lead(self):
        self.enquire(project=self.project)
        Lead.objects.filter(phone="9000000001").update(last_activity_at=timezone.now() - timedelta(days=3))
        self.enquire(project=self.project)
        self.assertEqual(Lead.objects.filter(phone="9000000001").count(), 2)

    def test_missing_consent_and_csrf(self):
        self.client.post(reverse("inquiry"), {"name": "Kavya", "phone": "9000000001"})
        self.assertFalse(Lead.objects.filter(phone="9000000001").exists())
        from django.test import Client

        strict = Client(enforce_csrf_checks=True)
        response = strict.post(reverse("inquiry"), {"name": "Kavya", "phone": "9000000001", "consent": "on"})
        self.assertEqual(response.status_code, 403)

    @override_settings(CRM_AUTO_ASSIGN_LEADS=False)
    def test_auto_assign_can_be_turned_off(self):
        self.enquire()
        self.assertIsNone(Lead.objects.get(phone="9000000001").assigned_to)


class LeadWorkflowTests(CRMTestCase):
    def test_agent_adds_note_to_own_lead_only(self):
        self.login(self.agent)
        self.client.post(reverse("crm:lead_note", args=[self.lead_mine.pk]), {"kind": "call", "body": "Discussed budget"})
        self.assertTrue(LeadNote.objects.filter(lead=self.lead_mine, author=self.agent, kind="call").exists())
        response = self.client.post(reverse("crm:lead_note", args=[self.lead_other.pk]), {"kind": "note", "body": "x"})
        self.assertIn(response.status_code, (403, 404))
        self.assertFalse(LeadNote.objects.filter(lead=self.lead_other).exists())

    def test_stage_update_and_new_stages(self):
        self.login(self.agent)
        response = self.client.post(reverse("crm:lead_stage", args=[self.lead_mine.pk]), {"stage": "negotiation"})
        self.assertIn(response.status_code, (200, 302))
        self.lead_mine.refresh_from_db()
        self.assertEqual(self.lead_mine.stage, "negotiation")
        self.assertEqual(self.lead_mine.get_stage_display(), "Negotiation")
        self.assertEqual(dict(Lead.STAGES)["won"], "Converted")

    def test_completed_visit_moves_lead_forward(self):
        visit = SiteVisit.objects.create(lead=self.lead_mine, agent=self.agent, project=self.project,
                                         scheduled_at=timezone.now() + timedelta(days=1))
        self.login(self.agent)
        self.client.post(reverse("crm:visit_status", args=[visit.pk]), {"status": "completed"})
        self.lead_mine.refresh_from_db()
        self.assertEqual(self.lead_mine.stage, "visit_done")

    def test_lead_list_filters_by_property(self):
        self.login(self.manager)
        response = self.client.get(reverse("crm:lead_list") + f"?project={self.project.pk}")
        self.assertContains(response, "Ravi Kumar")
        self.assertNotContains(response, "Neha Singh")

    def test_audit_never_stores_raw_phone(self):
        self.login(self.agent)
        self.client.get(reverse("crm:lead_edit", args=[self.lead_mine.pk]))
        data = {"name": "Ravi Kumar", "phone": "9123456789", "email": "", "intent": "inquiry", "stage": "contacted",
                "project": self.project.pk, "source": "Website", "message": "", "interested_configuration": ""}
        self.client.post(reverse("crm:lead_edit", args=[self.lead_mine.pk]), data)
        for entry in AuditLog.objects.filter(action__startswith="lead"):
            self.assertNotIn("9123456789", str(entry.changes))
            self.assertNotIn("9876543210", str(entry.changes))


class SystemCheckTests(CRMTestCase):
    def test_only_superusers_can_run_checks(self):
        for user in (self.manager, self.editor, self.agent):
            self.login(user)
            self.assertEqual(self.client.get(reverse("crm:system_check")).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("crm:system_check")).status_code, 302)

    def test_checks_report_real_results_and_change_nothing(self):
        self.login(self.admin)
        counts = (Lead.objects.count(), SiteVisit.objects.count(), Project.objects.count())
        response = self.client.get(reverse("crm:system_check"))
        self.assertEqual(response.status_code, 200)
        keys = {r.key for r in response.context["results"]}
        self.assertTrue({"database", "published", "enquiry", "permissions"} <= keys)
        response = self.client.post(reverse("crm:system_check"))
        self.assertEqual(response.status_code, 200)
        results = {r.key: r for r in response.context["results"]}
        self.assertEqual(results["leads"].status, "pass", results["leads"].summary)
        self.assertEqual(results["visits"].status, "pass", results["visits"].summary)
        self.assertEqual(results["enquiry"].status, "pass", results["enquiry"].summary)
        self.assertEqual((Lead.objects.count(), SiteVisit.objects.count(), Project.objects.count()), counts)
        self.assertTrue(AuditLog.objects.filter(action="diagnostics.run").exists())
        self.assertContains(response, "Run with write tests")


class BulkHistoryInventoryTests(MediaTestCase):
    def test_bulk_archive_and_history(self):
        other = Project.objects.create(
            name="Second Draft", slug="second-draft", builder=self.builder, location=self.location,
            price_from=Decimal("1000000"), publication_status=Project.DRAFT,
        )
        self.login(self.editor)
        response = self.client.post(reverse("crm:project_bulk"), {"action": "archive", "ids": [self.project.pk, other.pk], "next_status": "active"})
        self.assertEqual(response.status_code, 302)
        self.project.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(self.project.publication_status, Project.ARCHIVED)
        self.assertEqual(other.publication_status, Project.ARCHIVED)
        history = self.client.get(reverse("crm:project_history", args=[self.project.pk]))
        self.assertContains(history, "Archived")
        self.assertContains(history, "Acme Heights")

    def test_bulk_publish_skips_incomplete_and_blocks_editors(self):
        ready = self.complete(self.project)
        draft = Project.objects.create(
            name="Thin Draft", slug="thin-draft", builder=self.builder, location=self.location,
            price_from=Decimal("1000000"), publication_status=Project.DRAFT,
        )
        self.login(self.editor)
        self.assertEqual(self.client.post(reverse("crm:project_bulk"), {"action": "publish", "ids": [ready.pk]}).status_code, 403)
        ready.refresh_from_db()
        self.assertEqual(ready.publication_status, Project.PUBLISHED)
        self.login(self.manager)
        self.client.post(reverse("crm:project_bulk"), {"action": "publish", "ids": [ready.pk, draft.pk]})
        ready.refresh_from_db()
        draft.refresh_from_db()
        self.assertEqual(ready.publication_status, Project.PUBLISHED)
        self.assertEqual(draft.publication_status, Project.DRAFT)

    def test_agent_cannot_bulk_change_properties(self):
        self.login(self.agent)
        self.assertEqual(self.client.post(reverse("crm:project_bulk"), {"action": "archive", "ids": [self.project.pk]}).status_code, 403)

    def test_inventory_lists_recorded_floor_plans_only(self):
        FloorPlan.objects.create(project=self.project, configuration="3 BHK", title="Type A", super_area_sqft=Decimal("1650"), price=Decimal("15500000"))
        self.login(self.editor)
        response = self.client.get(reverse("crm:inventory"))
        self.assertContains(response, "Type A")
        self.assertContains(response, "3 BHK")
        self.assertNotContains(response, "Unit 1204")

    def test_overlapping_visit_for_the_same_agent_is_rejected(self):
        when = timezone.now() + timedelta(days=2)
        SiteVisit.objects.create(lead=self.lead_mine, agent=self.agent, project=self.project, scheduled_at=when)
        self.login(self.manager)
        slot = timezone.localtime(when + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M")
        self.client.post(reverse("crm:visit_create"), {
            "lead": self.lead_other.pk, "project": self.project.pk, "agent": self.agent.pk,
            "scheduled_at": slot, "status": "scheduled",
        })
        self.assertEqual(SiteVisit.objects.filter(agent=self.agent).count(), 1)
        later = timezone.localtime(when + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")
        self.client.post(reverse("crm:visit_create"), {
            "lead": self.lead_other.pk, "project": self.project.pk, "agent": self.agent.pk,
            "scheduled_at": later, "status": "scheduled",
        })
        self.assertEqual(SiteVisit.objects.filter(agent=self.agent).count(), 2)


EMBED = (
    '<iframe src="https://www.google.com/maps/embed?pb=!1m14!1m8!1m3!1d3504'
    '!2d77.391029!3d28.535516!3m2!1i1024!2i768" width="600" height="450"></iframe>'
)


class MapEmbedSaveTests(CRMTestCase):
    def test_location_editor_has_no_coordinate_fields(self):
        self.login(self.editor)
        response = self.client.get(reverse("crm:project_edit", args=[self.project.slug]) + "?section=map")
        self.assertContains(response, "maps_embed_url")
        self.assertNotContains(response, 'name="latitude"')
        self.assertNotContains(response, 'name="longitude"')

    def test_iframe_save_stores_pin_and_clearing_it_removes_the_pin(self):
        project = Project.objects.create(
            name="Map Villa", slug="map-villa", builder=self.builder, location=self.location,
            price_from=Decimal("10000000"), bhk="3 BHK", area_sqft=1500,
            latitude=Decimal("1.000000"), longitude=Decimal("2.000000"),
            publication_status=Project.DRAFT, is_published=False,
        )
        self.login(self.editor)
        url = reverse("crm:project_edit", args=[project.slug]) + "?section=map"
        posted = self.client.post(url, {
            "section": "map",
            "maps_embed_url": EMBED,
            "conn-TOTAL_FORMS": "1",
            "conn-INITIAL_FORMS": "0",
            "conn-MIN_NUM_FORMS": "0",
            "conn-MAX_NUM_FORMS": "20",
            "conn-0-category": "metro",
            "conn-0-name": "",
            "conn-0-distance_note": "",
        })
        self.assertEqual(posted.status_code, 302, posted.content.decode()[:500] if posted.status_code != 302 else "")
        project.refresh_from_db()
        self.assertEqual(project.latitude, Decimal("28.535516"))
        self.assertEqual(project.longitude, Decimal("77.391029"))
        self.assertIn("/maps/embed", project.maps_embed_url)

        cleared = self.client.post(url, {
            "section": "map",
            "maps_embed_url": "",
            "conn-TOTAL_FORMS": "1",
            "conn-INITIAL_FORMS": "0",
            "conn-MIN_NUM_FORMS": "0",
            "conn-MAX_NUM_FORMS": "20",
            "conn-0-category": "metro",
            "conn-0-name": "",
            "conn-0-distance_note": "",
        })
        self.assertEqual(cleared.status_code, 302)
        project.refresh_from_db()
        self.assertEqual(project.maps_embed_url, "")
        self.assertIsNone(project.latitude)
        self.assertIsNone(project.longitude)

    def test_manual_pin_without_an_embed_survives_other_edits(self):
        project = Project.objects.create(
            name="Old Pin", slug="old-pin", builder=self.builder, location=self.location,
            price_from=Decimal("9000000"),
            latitude=Decimal("28.420000"), longitude=Decimal("77.480000"),
        )
        project.name = "Old Pin Renamed"
        project.save(update_fields=["name"])
        project.refresh_from_db()
        self.assertEqual(project.latitude, Decimal("28.420000"))
        self.assertEqual(project.longitude, Decimal("77.480000"))


class FullTitleSlugTests(CRMTestCase):
    TITLE = "Ivory County Sector 150 Noida Luxury Apartments in Noida"

    def test_blank_slug_uses_the_full_title_and_saves(self):
        from django.utils.text import slugify

        project = Project.objects.create(
            name=self.TITLE, slug="short-slug", builder=self.builder, location=self.location,
            price_from=Decimal("10000000"), publication_status=Project.DRAFT, is_published=False,
        )
        expected = slugify(self.TITLE)
        self.assertGreater(len(expected), 50)
        self.login(self.editor)
        response = self.client.post(
            reverse("crm:project_edit", args=[project.slug]) + "?section=seo",
            {
                "section": "seo",
                "slug": expected,
                "seo_title": "",
                "seo_description": "",
                "focus_keyword": "",
                "secondary_keywords": "",
                "canonical_url": "",
                "robots_index": "",
                "robots_follow": "",
                "twitter_card": "summary_large_image",
                "schema_type": "",
                "custom_schema_json": "",
                "redirect_url": "",
                "faqs-TOTAL_FORMS": "0",
                "faqs-INITIAL_FORMS": "0",
                "faqs-MIN_NUM_FORMS": "0",
                "faqs-MAX_NUM_FORMS": "10",
            },
        )
        form = response.context.get("form") if response.context else None
        self.assertEqual(response.status_code, 302, form.errors if form else response.status_code)
        project.refresh_from_db()
        self.assertEqual(project.slug, expected)
        self.assertEqual(project.get_absolute_url(), f"/properties/{expected}/")

        form = ProjectForm({"slug": ""}, instance=project, only_fields=["slug"])
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["slug"], expected)

    def test_short_unique_prefix_opens_the_full_slug(self):
        from django.utils.text import slugify

        full = slugify(self.TITLE)
        project = Project.objects.create(
            name=self.TITLE, slug=full, builder=self.builder, location=self.location,
            price_from=Decimal("10000000"), publication_status=Project.PUBLISHED, is_published=True,
        )
        self.login(self.editor)
        short = "/dashboard/projects/ivory-county-sector-150-noida/?section=publish"
        response = self.client.get(short)
        self.assertEqual(response.status_code, 301)
        self.assertIn(f"/dashboard/projects/{full}/", response.url)
        self.assertIn("section=publish", response.url)
        self.assertEqual(self.client.get(response.url).status_code, 200)
        public = self.client.get("/properties/ivory-county-sector-150-noida/")
        self.assertEqual(public.status_code, 301)
        self.assertEqual(public.url, project.get_absolute_url())
