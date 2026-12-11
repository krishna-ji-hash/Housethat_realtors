"""Add / edit property screen: details, media, floor plans, amenities and the publication workflow."""

import logging

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from django.contrib.contenttypes.models import ContentType

from realty.editorial import unique_slug
from realty.models import (
    ConstructionUpdate, FloorPlan, InventoryUnit, Location, Project, ProjectAmenity, ProjectImage, Tower,
)
from realty.templatetags.realty_tags import warm_derivatives

from . import audit
from .access import leads_for
from .decorators import dashboard_view
from .forms import (
    ConnectivityFormSet,
    ConstructionUpdateForm,
    FloorPlanForm,
    GalleryUploadForm,
    ProjectFAQFormSet,
    ProjectForm,
    ProjectSiteForm,
    SpecificationFormSet,
    StatusActionForm,
    TowerForm,
    UnitForm,
)
from .notifications import notify
from .models import AuditLog
from .publishing import TRANSITIONS, WorkflowError, allowed_actions, record, set_status, transition
from .roles import SEO_MANAGER, has_role
from .slug_urls import is_redirect
from realty.placement import (
    bust_placement_cache,
    ensure_placements,
    placement_rows_for_form,
    read_placements_from_post,
    sync_placements,
)

logger = logging.getLogger(__name__)

FORM_ID = "pf"
AMENITY_CHOICES = [(k, label) for k, label in ProjectAmenity.KINDS if k != "other"]
TRACKED_FILES = {"brochure", "og_image"}
WORKFLOW_STEPS = [Project.DRAFT, Project.PENDING, Project.PUBLISHED, Project.ARCHIVED]
ACTION_LABELS = {
    "submit": "Submit for Review",
    "publish": "Publish",
    "reject": "Send Back to Draft",
    "unpublish": "Unpublish",
    "archive": "Archive",
    "restore": "Restore as Draft",
}
# One section at a time: choose → fill → update. `needed` = required before publish.
# Same order as the public property page tabs, then admin-only tabs.
SITE_TAB_KEYS = (
    "description",  # Overview
    "basic",        # Details
    "floorplans",   # Price & Plans
    "amenities",
    "images",       # Gallery
    "map",          # Location
    "builder",
    "specs",
    "media",        # Video & brochure (Overview media)
)
ADMIN_TAB_KEYS = ("seo", "display", "publish")
# Required path for create / publish blockers checklist.
SIMPLE_STEP_KEYS = ("basic", "description", "images", "publish")
OPTIONAL_SECTION_KEYS = tuple(k for k in (*SITE_TAB_KEYS, *ADMIN_TAB_KEYS) if k not in SIMPLE_STEP_KEYS)

EDITOR_SECTIONS = {
    "description": {
        "label": "Overview",
        "short": "Website",
        "site": "Overview",
        "hint": "Short line under the title, full Project Overview text, and highlight bullets.",
        "fields": ["short_description", "description", "highlights"],
        "extras": (),
        "needed": True,
    },
    "basic": {
        "label": "Details",
        "short": "Website",
        "site": "Details",
        "hint": "Title, builder, location, type, area and starting price — header + Details grid.",
        "fields": [
            "name", "project_name", "builder", "location", "property_type", "category", "status", "bhk",
            "carpet_area_sqft", "carpet_area_max_sqft", "area_sqft", "area_max_sqft",
            "land_area", "total_units", "price_from", "pre_launch_price", "price_per_sqft", "rate_basis",
            "floor", "facing", "availability", "possession_date", "possession_note", "rera_number",
            "rera_verified_at", "verified_at",
        ],
        "extras": (),
        "needed": True,
    },
    "floorplans": {
        "label": "Price & Plans",
        "short": "Website",
        "site": "Price & Plans",
        "hint": "Add a floor plan per BHK (image, area, price). Without plans, website uses Details price/area.",
        "fields": (),
        "extras": ("floorplans",),
        "needed": False,
    },
    "amenities": {
        "label": "Amenities",
        "short": "Website",
        "site": "Amenities",
        "hint": "Tick facilities shown on the Amenities tab (pool, gym, parking…).",
        "fields": (),
        "extras": ("amenities",),
        "needed": False,
    },
    "images": {
        "label": "Gallery",
        "short": "Website",
        "site": "Gallery",
        "hint": "Cover photo and gallery — first image is the cover.",
        "fields": ["image_alt"],
        "extras": ("media",),
        "needed": True,
    },
    "map": {
        "label": "Location",
        "short": "Website",
        "site": "Location",
        "hint": "Map pin + Nearest Connectivity list on the Location tab. Sector comes from Details → Location.",
        "fields": ["latitude", "longitude", "maps_embed_url"],
        "extras": ("connectivity",),
        "needed": False,
    },
    "builder": {
        "label": "Builder",
        "short": "Website",
        "site": "Builder",
        "hint": "Builder name is set in Details. Logo and About text edit on the Builder profile.",
        "fields": (),
        "extras": (),
        "needed": False,
    },
    "specs": {
        "label": "Specifications",
        "short": "Website",
        "site": "Specifications",
        "hint": "Finish and construction rows for the Specifications tab.",
        "fields": (),
        "extras": ("specs",),
        "needed": False,
    },
    "media": {
        "label": "Video & brochure",
        "short": "Website",
        "site": "Overview media",
        "hint": "Walkthrough video and brochure PDF on the Overview section.",
        "fields": ["video_url", "brochure"],
        "extras": (),
        "needed": False,
    },
    "seo": {
        "label": "SEO",
        "short": "Admin",
        "site": "SEO",
        "hint": "Manual title, keywords, H1, alt, OG and FAQs. Canonical/robots/schema stay automatic.",
        "fields": [
            "seo_title", "seo_description", "focus_keyword", "secondary_keywords", "seo_keywords", "seo_excerpt", "slug",
            "canonical_url", "robots_index", "robots_follow", "max_image_preview", "max_snippet", "max_video_preview",
            "meta_author", "meta_publisher", "meta_language", "breadcrumb_title", "breadcrumb_parent",
            "seo_h1", "image_alt", "og_title", "og_description", "og_image",
            "twitter_card", "twitter_title", "twitter_description", "twitter_image", "schema_type",
            "custom_schema_json", "redirect_url", "seo_last_modified", "custom_head_scripts",
        ],
        "extras": ("faqs",),
        "needed": False,
    },
    "display": {
        "label": "Website slots",
        "short": "Admin",
        "site": "Homepage",
        "hint": "Tick where this published project should appear. Lower order numbers show first.",
        "fields": (),
        "extras": ("placements",),
        "needed": False,
    },
    "publish": {
        "label": "Publish",
        "short": "Admin",
        "site": "Publish",
        "hint": "Submit for review or publish when required sections are done.",
        "fields": (),
        "extras": ("publish",),
        "needed": False,
    },
}
DEFAULT_EDITOR_SECTION = "basic"
# First save on /projects/new/ — only these fields (keeps the form short).
CREATE_FIELDS = [
    "name", "project_name", "builder", "location", "property_type", "category", "status", "bhk",
    "area_sqft", "area_max_sqft", "land_area", "total_units",
    "price_from", "pre_launch_price", "rera_number",
]


def _resolve_section(value):
    key = (value or "").strip().lower()
    return key if key in EDITOR_SECTIONS else DEFAULT_EDITOR_SECTION


def _section_nav():
    return [(key, meta["label"], meta["hint"]) for key, meta in EDITOR_SECTIONS.items()]


def _section_checklist(project):
    """Per-section fill status for the sidebar / tab highlights."""
    rows = []
    if not project.pk:
        for key, meta in EDITOR_SECTIONS.items():
            is_core = key in SIMPLE_STEP_KEYS
            rows.append({
                "key": key,
                "label": meta["label"],
                "short": meta.get("short", ""),
                "site": meta.get("site", meta["label"]),
                "hint": meta["hint"],
                "needed": meta.get("needed", False),
                "core": is_core,
                "status": "current" if key == "basic" else "empty",
                "note": "Start here" if key == "basic" else ("Save Details to keep data" if is_core else "Optional"),
            })
        return rows

    has_image = bool(project.image) or project.gallery.exists()
    has_desc = bool((project.description or "").strip() or (project.short_description or "").strip())
    has_price = bool(project.price_from and project.price_from > 0)
    has_area = bool(project.area_sqft or project.carpet_area_sqft)
    has_bhk = bool((project.bhk or "").strip())
    basic_ok = bool(project.name and project.builder_id and project.location_id and has_price and has_bhk and has_area)

    states = {
        "basic": ("done", "Done") if basic_ok else ("missing", "Still needed"),
        "description": ("done", "Done") if has_desc else ("missing", "Still needed"),
        "images": ("done", "Done") if has_image else ("missing", "Still needed"),
        "amenities": ("done", f"{project.project_amenities.count()} selected") if project.project_amenities.exists() else ("empty", "Skip if none"),
        "floorplans": ("done", f"{project.floor_plans.count()} plan(s)") if project.floor_plans.exists() else ("empty", "Skip if none"),
        "map": (
            ("done", "Google map + places")
            if (project.google_maps_embed_url or project.has_coordinates)
            and project.location_id and project.location.amenities.exists()
            else ("done", "Google map")
            if project.google_maps_embed_url
            else ("done", "Pin set")
            if project.has_coordinates
            else ("done", f"{project.location.amenities.count()} place(s)")
            if project.location_id and project.location.amenities.exists()
            else ("empty", "Skip if none")
        ),
        "specs": ("done", f"{project.specifications.count()} row(s)") if project.specifications.exists() else ("empty", "Skip if none"),
        "media": (
            ("done", "Added")
            if project.video_url or project.brochure
            else ("empty", "Skip if none")
        ),
        "seo": (
            ("done", "Set")
            if (project.seo_title or project.seo_description)
            else ("empty", "Skip if none")
        ),
        "builder": (
            ("done", project.builder.name[:40] + ("…" if len(project.builder.name) > 40 else ""))
            if project.builder_id
            else ("missing", "Set builder in Details")
        ),
        "display": ("done", "Configured"),
        "publish": (
            ("done", project.get_publication_status_display())
            if project.publication_status == Project.PUBLISHED
            else ("missing", "Finish required sections first")
            if project.publish_blockers()
            else ("ready", "Ready — publish now")
        ),
    }
    for key, meta in EDITOR_SECTIONS.items():
        status, note = states.get(key, ("empty", ""))
        rows.append({
            "key": key,
            "label": meta["label"],
            "short": meta.get("short", ""),
            "site": meta.get("site", meta["label"]),
            "hint": meta["hint"],
            "needed": meta.get("needed", False),
            "core": key in SIMPLE_STEP_KEYS,
            "status": status,
            "note": note,
        })
    return rows


def _next_incomplete_section(project):
    for row in _section_checklist(project):
        if row["core"] and row["status"] == "missing" and row["key"] != "publish":
            return row["key"]
    return "publish"


def _next_after(section):
    """Next must-do step after the current one (for the big Continue button)."""
    keys = list(SIMPLE_STEP_KEYS)
    if section in keys:
        idx = keys.index(section)
        if idx + 1 < len(keys):
            nxt = keys[idx + 1]
            return nxt, EDITOR_SECTIONS[nxt]["label"]
    return None, ""


# Map publish blockers / common fields → editor tab + where it shows on the site/CRM.
BLOCKER_MAP = {
    "Price": ("basic", "Details", "Starting price", "Details → Price"),
    "Configuration": ("basic", "Details", "Configuration (BHK)", "Details → Configuration"),
    "Super or carpet area": ("basic", "Details", "Super / carpet area", "Details → Area"),
    "Description": ("description", "Overview", "Project Overview text", "Overview → short line or full text"),
    "At least one image": ("images", "Gallery", "Cover / gallery photo", "Gallery → upload at least 1 image"),
}

FIELD_SECTION_HINTS = {
    "name": ("basic", "Property title"),
    "project_name": ("basic", "Project name"),
    "builder": ("basic", "Builder"),
    "location": ("basic", "Location"),
    "property_type": ("basic", "Property type"),
    "category": ("basic", "Transaction type"),
    "status": ("basic", "Construction status"),
    "bhk": ("basic", "Configuration"),
    "carpet_area_sqft": ("basic", "Carpet From"),
    "carpet_area_max_sqft": ("basic", "Carpet To"),
    "area_sqft": ("basic", "Total Size From"),
    "area_max_sqft": ("basic", "Total Size To"),
    "land_area": ("basic", "Total Land Area"),
    "total_units": ("basic", "Total Units"),
    "pre_launch_price": ("basic", "Pre-Launch Price"),
    "price_from": ("basic", "Price"),
    "price_per_sqft": ("basic", "Price per sq.ft."),
    "short_description": ("description", "Short line"),
    "description": ("description", "Project Overview"),
    "highlights": ("description", "Highlights"),
    "video_url": ("media", "Walkthrough video URL"),
    "brochure": ("media", "Brochure PDF"),
    "latitude": ("map", "Map latitude"),
    "longitude": ("map", "Map longitude"),
    "maps_embed_url": ("map", "Google Maps embed"),
    "image_alt": ("images", "Cover image alt text"),
    "seo_title": ("seo", "SEO title"),
    "seo_description": ("seo", "Meta description"),
    "slug": ("seo", "SEO slug"),
    "og_image": ("seo", "OG image"),
    "canonical_url": ("seo", "Canonical URL"),
}


def _section_meta(key):
    meta = EDITOR_SECTIONS.get(key) or {}
    return {
        "key": key,
        "label": meta.get("label", key),
        "where": meta.get("site") or meta.get("label") or key,
        "hint": meta.get("hint", ""),
    }


def _problem(severity, section_key, message, *, field="", field_label="", where=""):
    meta = _section_meta(section_key)
    return {
        "severity": severity,
        "section": section_key,
        "section_label": meta["label"],
        "where": where or f"{meta['where']} tab",
        "field": field,
        "field_label": field_label or field,
        "message": message,
    }


def _collect_editor_problems(project, *, form=None, uploads=None, specs=None, faqs=None, connectivity=None, section=None):
    """Structured issues with tab + field so staff know exactly where to fix."""
    problems = []
    seen = set()

    def add(item):
        key = (item["severity"], item["section"], item["field"], item["message"])
        if key in seen:
            return
        seen.add(key)
        problems.append(item)

    if form is not None:
        for err in form.non_field_errors():
            add(_problem("error", section or "basic", str(err), where="Current form"))
        for name, errors in form.errors.items():
            if name == "__all__":
                continue
            hint = FIELD_SECTION_HINTS.get(name)
            sec = hint[0] if hint else (section or "basic")
            label = hint[1] if hint else (form.fields[name].label if name in form.fields else name)
            for err in errors:
                add(_problem("error", sec, str(err), field=name, field_label=label))

    if uploads is not None and getattr(uploads, "errors", None):
        for err in uploads.errors.get("gallery_images", []):
            add(_problem("error", "images", str(err), field="gallery_images", field_label="Gallery upload", where="Gallery → Upload more images"))

    if specs is not None and getattr(specs, "non_form_errors", None):
        for err in specs.non_form_errors():
            add(_problem("error", "specs", str(err), where="Specifications tab"))

    if faqs is not None and getattr(faqs, "non_form_errors", None):
        for err in faqs.non_form_errors():
            add(_problem("error", "seo", str(err), where="SEO → FAQs"))

    if connectivity is not None and getattr(connectivity, "non_form_errors", None):
        for err in connectivity.non_form_errors():
            add(_problem("error", "map", str(err), where="Location → Nearest Connectivity"))

    if project.pk:
        for blocker in project.publish_blockers():
            mapped = BLOCKER_MAP.get(blocker)
            if mapped:
                sec, _label, field_label, where = mapped
                add(_problem(
                    "warning",
                    sec,
                    f"Required for publish: {blocker}.",
                    field=blocker,
                    field_label=field_label,
                    where=where,
                ))
            else:
                add(_problem("warning", "publish", f"Required for publish: {blocker}.", field=blocker, where="Publish tab"))

    severity_rank = {"error": 0, "warning": 1}
    problems.sort(key=lambda p: (severity_rank.get(p["severity"], 9), p["section_label"], p["message"]))
    return problems


def _annotate_photos(photos):
    """Label cover vs gallery photos so staff know which image is which."""
    gallery_n = 0
    cat_counts = {}
    category_labels = dict(ProjectImage.CATEGORIES)
    for index, photo in enumerate(photos, start=1):
        photo["index"] = index
        if photo.get("is_cover"):
            photo["role"] = "Cover"
            photo["label"] = "Cover image"
            photo["role_detail"] = "Listing card, property page hero, SEO / social fallback"
            photo["category"] = ""
            photo["category_label"] = "Cover"
        else:
            gallery_n += 1
            cat = ProjectImage.normalize_category(photo.get("category"))
            cat_label = category_labels.get(cat, "Gallery")
            where = ProjectImage.CATEGORY_WHERE.get(cat, "#gallery")
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
            n = cat_counts[cat]
            photo["category"] = cat
            photo["category_label"] = cat_label
            photo["role"] = f"{cat_label} {n}" if n > 1 else cat_label
            photo["label"] = f"{cat_label} · Photo {gallery_n}"
            photo["role_detail"] = where
    return photos


def _seo_only(user):
    return has_role(user, SEO_MANAGER) and not user.has_perm("realty.add_project") and not user.is_superuser


def _bind_to_form(*forms_):
    """Inputs live in several cards across the page, so they join the main form through the ``form`` attribute."""
    for form in forms_:
        for field in form.fields.values():
            field.widget.attrs["form"] = FORM_ID


def _files_in_use(name):
    return (
        Project.objects.filter(image=name).exists()
        or ProjectImage.objects.filter(image=name).exists()
        or FloorPlan.objects.filter(image=name).exists()
    )


def _delete_file_if_unused(field_file):
    name = getattr(field_file, "name", "")
    if not name or _files_in_use(name):
        return
    try:
        field_file.storage.delete(name)
    except OSError:
        logger.warning("Could not delete unused upload %s", name, exc_info=True)


def _sync_amenities(project, selected):
    valid = {key for key, _ in AMENITY_CHOICES}
    selected = set(selected) & valid
    existing = {a.kind: a for a in project.project_amenities.exclude(kind="other")}
    for kind, amenity in existing.items():
        if kind not in selected:
            amenity.delete()
    order = {key: i for i, (key, _) in enumerate(AMENITY_CHOICES)}
    ProjectAmenity.objects.bulk_create(
        ProjectAmenity(project=project, kind=kind, display_order=order[kind]) for kind in selected - set(existing)
    )


def _normalize_gallery_category(raw):
    return ProjectImage.normalize_category(raw)


def _banner_count(project):
    return project.gallery.filter(category="banner").count()


def _add_gallery(project, files, category="gallery"):
    created = []
    category = _normalize_gallery_category(category)
    pending = list(files or [])
    if pending and not project.image:
        project.image = pending[0]
        project.save(update_fields=["image", "updated_at"])
        created.append(project.image)
        pending = pending[1:]
    if category == "banner" and pending:
        slots = max(0, ProjectImage.BANNER_MAX - _banner_count(project))
        if len(pending) > slots:
            raise ValueError(
                f"Banner max {ProjectImage.BANNER_MAX} images. Only {slots} more can be added."
            )
    start = (project.gallery.order_by("-display_order").values_list("display_order", flat=True).first() or 0) + 1
    for offset, upload in enumerate(pending):
        created.append(
            ProjectImage.objects.create(
                project=project,
                image=upload,
                category=category,
                display_order=start + offset,
            ).image
        )
    return created


def _update_alt_texts(project, data):
    valid_categories = {key for key, _ in ProjectImage.CATEGORIES}
    pending_banner = 0
    updates = []
    for photo in project.gallery.all():
        changed = []
        key = f"alt_{photo.pk}"
        if key in data:
            text = data.get(key, "").strip()[:160]
            if text != photo.alt_text:
                photo.alt_text = text
                changed.append("alt_text")
        cat_key = f"category_{photo.pk}"
        new_cat = photo.category
        if cat_key in data:
            cat = ProjectImage.normalize_category(data.get(cat_key))
            if cat in valid_categories and cat != photo.category:
                new_cat = cat
                photo.category = cat
                changed.append("category")
        if new_cat == "banner":
            pending_banner += 1
        if changed:
            updates.append((photo, changed))
    if pending_banner > ProjectImage.BANNER_MAX:
        raise ValueError(f"Banner max {ProjectImage.BANNER_MAX} images. Move extra photos to Gallery / Overview.")
    for photo, changed in updates:
        photo.save(update_fields=[*changed, "updated_at"])


def _warm_later(images):
    def run():
        for image in images:
            warm_derivatives(image)
    transaction.on_commit(run)


def _connectivity_qs_location(project):
    """LocationAmenity rows belong to the sector, not the project."""
    if project.pk and project.location_id:
        return project.location
    return Location()


def _editor_context(request, project, form, uploads, specs, selected, floor_form=None, open_floor_dialog=False, section=None, faqs=None, connectivity=None):
    if floor_form is None:
        floor_form, open_from_session = _pop_floorplan_form(request)
        if open_from_session:
            open_floor_dialog = True
    if connectivity is None:
        connectivity = ConnectivityFormSet(instance=_connectivity_qs_location(project), prefix="conn")
    user = request.user
    is_new = project.pk is None
    gallery = list(project.gallery.all()) if not is_new else []
    photos = []
    if project.image:
        photos.append({"pk": 0, "image": project.image, "alt": project.image_alt, "is_cover": True, "category": ""})
    photos += [
        {
            "pk": p.pk,
            "image": p.image,
            "alt": p.alt_text,
            "is_cover": False,
            "category": ProjectImage.normalize_category(p.category),
            "obj": p,
        }
        for p in gallery
    ]
    photos = _annotate_photos(photos)
    section = _resolve_section(section or DEFAULT_EDITOR_SECTION)
    section_meta = EDITOR_SECTIONS[section]
    checklist = _section_checklist(project)
    by_key = {row["key"]: row for row in checklist}
    site_tabs = [by_key[key] for key in SITE_TAB_KEYS if key in by_key]
    admin_tabs = [by_key[key] for key in ADMIN_TAB_KEYS if key in by_key]
    simple_steps = [by_key[key] for key in SIMPLE_STEP_KEYS if key in by_key]
    optional_steps = [by_key[key] for key in OPTIONAL_SECTION_KEYS if key in by_key]
    next_key, next_label = _next_after(section)
    missing_core = [row for row in simple_steps if row["status"] == "missing" and row["key"] != "publish"]
    nav_keys = list(SITE_TAB_KEYS) + list(ADMIN_TAB_KEYS)
    nav_idx = nav_keys.index(section) if section in nav_keys else 0
    prev_nav_key = nav_keys[nav_idx - 1] if nav_idx > 0 else ""
    next_nav_key = nav_keys[nav_idx + 1] if nav_idx + 1 < len(nav_keys) else ""
    editor_problems = _collect_editor_problems(
        project, form=form, uploads=uploads, specs=specs, faqs=faqs, connectivity=connectivity, section=section,
    )
    section_problems = [p for p in editor_problems if p["section"] == section]
    public_absolute_url = ""
    if not is_new and getattr(project, "slug", None):
        try:
            public_absolute_url = request.build_absolute_uri(project.get_absolute_url())
        except Exception:
            public_absolute_url = project.get_absolute_url()
    ctx = {
        "project": project,
        "is_new": is_new,
        "form": form,
        "uploads": uploads,
        "specs": specs,
        "faqs": faqs,
        "connectivity": connectivity,
        "public_absolute_url": public_absolute_url,
        "photos": photos,
        "gallery_count": len(gallery),
        "gallery_categories": ProjectImage.CATEGORIES,
        "gallery_category_guide": ProjectImage.category_guide(),
        "gallery_category_flat": ProjectImage.category_guide_flat(),
        "banner_max": ProjectImage.BANNER_MAX,
        "banner_count": 0 if is_new else _banner_count(project),
        "banner_slots": ProjectImage.BANNER_MAX if is_new else max(0, ProjectImage.BANNER_MAX - _banner_count(project)),
        "amenities": [{"key": k, "label": label, "checked": k in selected} for k, label in AMENITY_CHOICES],
        "form_id": FORM_ID,
        "can_publish": user.has_perm("realty.publish_project"),
        "can_delete": user.has_perm("realty.delete_project"),
        "steps": [(s, dict(Project.PUBLICATION)[s]) for s in WORKFLOW_STEPS],
        "placement_rows": placement_rows_for_form(project),
        "editor_section": section,
        "editor_section_meta": section_meta,
        "editor_sections": _section_nav(),
        "section_checklist": checklist,
        "site_tabs": site_tabs,
        "admin_tabs": admin_tabs,
        "simple_steps": simple_steps,
        "optional_steps": optional_steps,
        "missing_sections": missing_core,
        "editor_problems": editor_problems,
        "section_problems": section_problems,
        "next_section_key": next_key,
        "next_section_label": next_label,
        "prev_nav_key": prev_nav_key,
        "prev_nav_label": EDITOR_SECTIONS[prev_nav_key]["label"] if prev_nav_key else "",
        "next_nav_key": next_nav_key,
        "next_nav_label": EDITOR_SECTIONS[next_nav_key]["label"] if next_nav_key else "",
        "create_mode": is_new,
    }
    if is_new:
        ctx.update({
            "floor_plans": [],
            "floor_form": FloorPlanForm(prefix="fp"),
            "open_floor_dialog": False,
            "actions": [],
            "blockers": [],
            "history": [],
            "public_url": "",
            "preview_url": "",
        })
    else:
        ctx.update({
            "floor_plans": list(project.floor_plans.all()),
            "floor_form": floor_form or FloorPlanForm(prefix="fp"),
            "open_floor_dialog": open_floor_dialog,
            "actions": [(a, ACTION_LABELS[a]) for a in allowed_actions(project, user)],
            "blockers": project.publish_blockers(),
            "history": project.status_changes.select_related("changed_by")[:6],
            "public_url": project.get_absolute_url() if project.publication_status == Project.PUBLISHED and project.slug else "",
            "preview_url": (project.get_absolute_url() + "?preview=1") if project.slug else "",
        })
        if user.has_perm("realty.view_lead"):
            visible = leads_for(user).filter(project=project)
            ctx["recent_leads"] = list(visible.order_by("-created_at")[:5])
            ctx["lead_total"] = visible.count()
            ctx["leads_url"] = reverse("crm:lead_list") + f"?project={project.pk}"
    return ctx


def _render_editor(request, project, *, form=None, uploads=None, specs=None, faqs=None, connectivity=None, selected=None, section=None, **extra):
    can_verify = request.user.has_perm("realty.publish_project")
    is_new = project.pk is None
    section = _resolve_section(section or DEFAULT_EDITOR_SECTION)
    cfg_fields = list(EDITOR_SECTIONS[section]["fields"])
    if is_new:
        # Create page: any tab can open. First real save still goes through Details (CREATE_FIELDS).
        only_fields = list(CREATE_FIELDS) if section == "basic" else cfg_fields
    else:
        only_fields = cfg_fields
    form = form or ProjectForm(
        instance=project,
        can_verify=can_verify,
        only_fields=only_fields,
    )
    uploads = uploads or GalleryUploadForm()
    specs = specs or SpecificationFormSet(instance=project if project.pk else Project(), prefix="spec")
    faqs = faqs or ProjectFAQFormSet(instance=project if project.pk else Project(), prefix="faqs")
    connectivity = connectivity or ConnectivityFormSet(
        instance=_connectivity_qs_location(project), prefix="conn",
    )
    if selected is None:
        selected = set(project.project_amenities.values_list("kind", flat=True)) if project.pk else set()
    bind = [form, uploads]
    show_specs = section is None or "specs" in EDITOR_SECTIONS.get(section, {}).get("extras", ())
    if show_specs:
        bind.extend([specs.management_form, *specs.forms])
    show_faqs = section is None or "faqs" in EDITOR_SECTIONS.get(section, {}).get("extras", ())
    if show_faqs:
        bind.extend([faqs.management_form, *faqs.forms])
    show_connectivity = section is None or "connectivity" in EDITOR_SECTIONS.get(section, {}).get("extras", ())
    if show_connectivity:
        bind.extend([connectivity.management_form, *connectivity.forms])
    _bind_to_form(*bind)
    return render(
        request,
        "crm/catalog/property_form.html",
        _editor_context(
            request, project, form, uploads, specs, selected,
            section=section, faqs=faqs, connectivity=connectivity, **extra,
        ),
    )


def _editor_redirect(project, section=None):
    url = reverse("crm:project_edit", kwargs={"slug": project.slug})
    if section:
        url = f"{url}?section={section}"
    return redirect(url)


def _resolve_project(request, slug, *, viewname="crm:project_edit", **extra):
    """Load project by slug or legacy pk; 301 GET/HEAD to canonical slug URL when needed."""
    from .slug_urls import get_content_or_redirect

    result = get_content_or_redirect(
        request,
        Project.objects.select_related("builder", "location"),
        slug,
        viewname=viewname,
        **extra,
    )
    return result


def _save(request, project, *, section=None):
    user = request.user
    is_new = project.pk is None
    section = "basic" if is_new else _resolve_section(section or request.POST.get("section"))
    cfg = EDITOR_SECTIONS[section]
    only_fields = list(CREATE_FIELDS) if is_new else list(cfg["fields"])
    extras = set() if is_new else set(cfg["extras"])
    can_verify = user.has_perm("realty.publish_project")

    form = None
    form_ok = True
    if only_fields:
        form = ProjectForm(
            request.POST, request.FILES, instance=project, can_verify=can_verify,
            only_fields=only_fields,
        )
        form_ok = form.is_valid()
    else:
        # Side-effect-only sections (amenities / placements / specs / publish UI).
        form_ok = True

    uploads = GalleryUploadForm(request.POST, request.FILES) if "media" in extras else GalleryUploadForm()
    uploads_ok = uploads.is_valid() if "media" in extras else True
    if "specs" in extras:
        specs = SpecificationFormSet(request.POST, instance=project if not is_new else Project(), prefix="spec")
        specs_ok = specs.is_valid()
    else:
        specs = SpecificationFormSet(instance=project if project.pk else Project(), prefix="spec")
        specs_ok = True
    if "faqs" in extras:
        faqs = ProjectFAQFormSet(request.POST, instance=project if not is_new else Project(), prefix="faqs")
        faqs_ok = faqs.is_valid()
    else:
        faqs = ProjectFAQFormSet(instance=project if project.pk else Project(), prefix="faqs")
        faqs_ok = True
    if "connectivity" in extras and project.location_id:
        connectivity = ConnectivityFormSet(
            request.POST, instance=_connectivity_qs_location(project), prefix="conn",
        )
        connectivity_ok = connectivity.is_valid()
    else:
        connectivity = ConnectivityFormSet(instance=_connectivity_qs_location(project), prefix="conn")
        connectivity_ok = True

    selected = set(request.POST.getlist("amenities")) if "amenities" in extras else (
        set(project.project_amenities.values_list("kind", flat=True)) if project.pk else set()
    )
    save_as_draft = request.POST.get("save_action") == "draft"
    # Publish / floor-plans sections have no main-form save.
    if not is_new and (
        section in ("publish", "builder")
        or (not only_fields and extras <= {"publish", "floorplans"})
    ):
        return _render_editor(request, project, section=section)

    valid = form_ok and uploads_ok and specs_ok and faqs_ok and connectivity_ok
    files = uploads.cleaned_data.get("gallery_images", []) if ("media" in extras and uploads_ok) else []
    gallery_category = (
        uploads.cleaned_data.get("gallery_category", "gallery")
        if ("media" in extras and uploads_ok)
        else "gallery"
    )
    live = (form.instance if form else project).publication_status == Project.PUBLISHED
    if valid and live:
        probe = form.instance if form else project
        blockers = probe.publish_blockers(extra_images=len(files))
        if blockers:
            if form is not None:
                form.add_error(None, "This property is live, so it must stay complete. Missing: " + ", ".join(blockers)
                               + ". Add them or unpublish it first.")
            else:
                messages.error(request, "This property is live, so it must stay complete. Missing: " + ", ".join(blockers))
            valid = False
    if valid and "media" in extras and gallery_category == "banner" and files and project.pk:
        # Cover promotion consumes the first file when cover is empty.
        will_gallery = len(files) - (0 if project.image else 1)
        slots = max(0, ProjectImage.BANNER_MAX - _banner_count(project))
        if will_gallery > slots:
            uploads.add_error(
                "gallery_images",
                f"Banner max {ProjectImage.BANNER_MAX} images. Only {slots} more can be added.",
            )
            valid = False
    if not valid:
        messages.error(request, "The property was not saved. Please fix the highlighted fields.")
        return _render_editor(
            request, project, form=form or ProjectForm(instance=project, can_verify=can_verify, only_fields=only_fields or None),
            uploads=uploads, specs=specs, faqs=faqs, connectivity=connectivity, selected=selected, section=section,
        )

    track_fields = list(form.fields.keys()) if form else []
    before = {} if is_new else audit.snapshot(Project.objects.get(pk=project.pk), track_fields or ["name"])
    new_images = []
    try:
        with transaction.atomic():
            if form is not None:
                obj = form.save(commit=False)
            else:
                obj = Project.objects.select_for_update().get(pk=project.pk)
            if is_new:
                obj.publication_status = Project.DRAFT
                obj.status_changed_by = user
            if not obj.slug:
                obj.slug = unique_slug(Project, obj.name or "property")
            if form is not None:
                obj.save()
            else:
                obj.save(update_fields=["updated_at"])
            if "specs" in extras:
                specs.instance = obj
                specs.save()
            if "faqs" in extras:
                faqs.instance = obj
                faqs.save()
            if "connectivity" in extras and obj.location_id:
                connectivity.instance = obj.location
                connectivity.save()
            if "amenities" in extras:
                _sync_amenities(obj, selected)
            if "media" in extras:
                new_images = _add_gallery(obj, files, category=gallery_category)
                _update_alt_texts(obj, request.POST)
            if "placements" in extras:
                sync_placements(obj, read_placements_from_post(request.POST))
            elif is_new:
                ensure_placements(obj)
            if is_new:
                record(obj, "", Project.DRAFT, user, "Created")
            elif save_as_draft and obj.publication_status == Project.PENDING:
                set_status(obj, Project.DRAFT, user, "Withdrawn from review", request=request)
    except ValueError as exc:
        messages.error(request, str(exc))
        return _render_editor(
            request, project, form=form or ProjectForm(instance=project, can_verify=can_verify, only_fields=only_fields or None),
            uploads=uploads, specs=specs, faqs=faqs, connectivity=connectivity, selected=selected, section=section,
        )
    except (DatabaseError, OSError) as exc:
        logger.exception("Property save failed")
        notify([user], level="error", category="save_failed", title="Property could not be saved",
               body="The database or file storage rejected the change. Nothing was saved.")
        label = (form.cleaned_data.get("name") if form and form.is_valid() else "") or getattr(project, "name", "")
        audit.log("project.failed", f"Failed to save property {label}", request=request,
                  changes={"error": exc.__class__.__name__})
        messages.error(request, "The property could not be saved because the database or file storage failed. Nothing was changed.")
        return _render_editor(
            request, project if not is_new else Project(),
            form=form or ProjectForm(instance=project, can_verify=can_verify),
            uploads=uploads, specs=specs, faqs=faqs, connectivity=connectivity, selected=selected, section=section,
        )

    bust_placement_cache()
    if is_new:
        changes = {"created": {"from": "", "to": str(obj)}}
    else:
        changes = audit.diff(obj, before, form.changed_data if form else [])
        for name in TRACKED_FILES & set(changes):
            changes[name] = {"from": "previous file", "to": "new file uploaded"}
        if "amenities" in extras:
            changes["amenities"] = {"from": "", "to": ", ".join(sorted(selected)) or "none"}
        if "placements" in extras:
            changes["placements"] = {"from": "", "to": "updated"}
        if "specs" in extras:
            changes["specifications"] = {"from": "", "to": "updated"}
        if "faqs" in extras:
            changes["faqs"] = {"from": "", "to": "updated"}
        if "connectivity" in extras:
            changes["connectivity"] = {"from": "", "to": "updated"}
    if new_images:
        changes["images"] = {"from": "", "to": f"{len(new_images)} uploaded"}
    audit.log(f"project.{'created' if is_new else 'updated'}", f"{'Created' if is_new else 'Updated'} property {obj}",
              request=request, target=obj, changes=changes)
    _warm_later(new_images)

    section_label = cfg["label"] if cfg else "Property"
    next_key, next_label = _next_after(section)
    if is_new:
        messages.success(
            request,
            f"“{obj.name}” saved as draft. Next — fill Overview (Step 2).",
        )
    elif save_as_draft:
        messages.success(request, "Saved as draft.")
    elif section == "display" and "placements" in extras:
        messages.success(request, "Website display settings saved. Homepage and listing slots updated.")
    elif next_key and section in SIMPLE_STEP_KEYS:
        messages.success(request, f"{section_label} saved. Next → {next_label}.")
    else:
        messages.success(request, f"{section_label} saved.")
    if new_images:
        messages.success(request, f"{len(new_images)} image{'s' if len(new_images) != 1 else ''} uploaded.")
    missing = obj.publish_blockers()
    if missing and obj.publication_status != Project.PUBLISHED:
        messages.warning(request, "Needed before publishing: " + ", ".join(missing) + ".")
    if is_new:
        return _editor_redirect(obj, _next_incomplete_section(obj))
    # Advance along the simple 4-step path after each must-do save.
    if next_key and section in SIMPLE_STEP_KEYS and section != "publish":
        return _editor_redirect(obj, next_key)
    return _editor_redirect(obj, section)


@dashboard_view("realty.add_project")
def project_create(request):
    project = Project(publication_status=Project.DRAFT, is_published=False, area_sqft=0)
    if request.method == "POST":
        return _save(request, project)
    return _render_editor(request, project, section=request.GET.get("section"))


@dashboard_view("realty.change_project")
def project_edit(request, slug):
    from .slug_urls import is_redirect

    project = _resolve_project(request, slug, viewname="crm:project_edit")
    if is_redirect(project):
        return project
    if _seo_only(request.user):
        return _seo_edit(request, project)
    section = _resolve_section(request.POST.get("section") if request.method == "POST" else request.GET.get("section"))
    if request.method == "POST":
        return _save(request, project, section=section)
    return _render_editor(request, project, section=section)


def _seo_edit(request, project):
    from .catalog_views import _save_with_alerts

    form = ProjectForm(request.POST or None, instance=project, seo_only=True)
    if request.method == "POST":
        if form.is_valid():
            if _save_with_alerts(request, form, action="project", label="Project", target_label=project.name):
                messages.success(request, "SEO details saved.")
                return redirect("crm:project_edit", slug=project.slug)
        else:
            messages.error(request, "Changes were not saved. Please fix the highlighted fields.")
    return render(request, "crm/form.html", {
        "form": form, "title": f"Edit SEO · {project.name}", "back_url": "crm:project_list", "submit": "Save SEO",
        "object": project, "seo_only": True,
        "public_url": project.get_absolute_url() if project.publication_status == Project.PUBLISHED else "",
    })


def _editable_project(request, slug, *, viewname="crm:project_edit", **extra):
    if _seo_only(request.user):
        raise PermissionDenied
    project = _resolve_project(request, slug, viewname=viewname, **extra)
    if is_redirect(project):
        return project
    return project


def _back_to_editor(project, anchor="media"):
    section = {
        "media": "images",
        "floor-plans": "floorplans",
        "publication": "publish",
        "website-display": "display",
    }.get(anchor, anchor if anchor in EDITOR_SECTIONS else "basic")
    return _editor_redirect(project, section)


def _project_file_names(project):
    names = []
    for field in ("image", "brochure", "master_plan"):
        stored = getattr(project, field, None)
        if stored and getattr(stored, "name", ""):
            names.append(stored.name)
    for photo in project.gallery.all():
        if photo.image and photo.image.name:
            names.append(photo.image.name)
    for plan in project.floor_plans.all():
        if plan.image and plan.image.name:
            names.append(plan.image.name)
    for update in project.construction_updates.all():
        if update.image and update.image.name:
            names.append(update.image.name)
    return names


def _delete_stored_names(names):
    from django.core.files.storage import default_storage

    for name in names:
        try:
            if name and default_storage.exists(name):
                default_storage.delete(name)
        except OSError:
            logger.warning("Could not delete project file %s", name, exc_info=True)


def _purge_project(project, *, request=None, user=None):
    """Remove a property from the CRM and website, including uploaded media."""
    label = str(project)
    pk = project.pk
    files = _project_file_names(project)
    with transaction.atomic():
        project.delete()
    _delete_stored_names(files)
    bust_placement_cache()
    audit.log(
        "project.deleted",
        f"Deleted property {label}",
        request=request,
        actor=user,
        changes={"id": {"from": str(pk), "to": ""}, "name": {"from": label, "to": ""}},
    )
    return label


@dashboard_view("realty.change_project")
@require_POST
def project_image_delete(request, slug, image_pk):
    project = _editable_project(request, slug)
    if is_redirect(project):
        return project
    gallery = list(project.gallery.all())
    removing_cover = image_pk == 0
    remaining = len(gallery) + (1 if project.image else 0) - 1
    if project.publication_status == Project.PUBLISHED and remaining < 1:
        messages.error(request, "A live property needs at least one image. Upload another image or unpublish it first.")
        return _back_to_editor(project)
    with transaction.atomic():
        if removing_cover:
            if not project.image:
                messages.error(request, "There is no cover image to remove.")
                return _back_to_editor(project)
            old = project.image
            old_name = old.name
            if gallery:
                promoted = gallery[0]
                project.image = promoted.image.name
                project.image_alt = promoted.alt_text
                promoted.delete()
            else:
                project.image = ""
                project.image_alt = ""
            project.save(update_fields=["image", "image_alt", "updated_at"])
            label = "Cover image removed" + (" and the next image is now the cover." if gallery else ".")
        else:
            photo = get_object_or_404(ProjectImage, pk=image_pk, project=project)
            old = photo.image
            old_name = old.name
            photo.delete()
            label = "Image removed."
    _delete_file_if_unused(old)
    audit.log("project.image_removed", f"Removed an image from {project.name}", request=request, target=project,
              changes={"image": {"from": old_name.rsplit("/", 1)[-1], "to": "removed"}})
    messages.success(request, label)
    return _back_to_editor(project)


@dashboard_view("realty.change_project")
@require_POST
def project_images_delete_all(request, slug):
    """Remove cover + every gallery image in one action (blocked while published)."""
    project = _editable_project(request, slug)
    if is_redirect(project):
        return project
    if project.publication_status == Project.PUBLISHED:
        messages.error(request, "Cannot remove all images from a live property. Unpublish first.")
        return _back_to_editor(project)
    gallery = list(project.gallery.all())
    if not project.image and not gallery:
        messages.info(request, "There are no images to delete.")
        return _back_to_editor(project)
    old_files = []
    if project.image:
        old_files.append(project.image)
    old_files.extend(photo.image for photo in gallery)
    with transaction.atomic():
        for photo in gallery:
            photo.delete()
        if project.image:
            project.image = ""
            project.image_alt = ""
            project.save(update_fields=["image", "image_alt", "updated_at"])
    for field_file in old_files:
        _delete_file_if_unused(field_file)
    audit.log(
        "project.images_cleared",
        f"Deleted all images from {project.name}",
        request=request,
        target=project,
        changes={"images": {"from": str(len(old_files)), "to": "0"}},
    )
    messages.success(request, f"Deleted all {len(old_files)} image(s).")
    return _back_to_editor(project)


@dashboard_view("realty.change_project")
@require_POST
def project_image_cover(request, slug, image_pk):
    project = _editable_project(request, slug)
    if is_redirect(project):
        return project
    photo = get_object_or_404(ProjectImage, pk=image_pk, project=project)
    with transaction.atomic():
        new_cover, new_alt = photo.image.name, photo.alt_text
        if project.image:
            photo.image, photo.alt_text = project.image.name, project.image_alt
            photo.save(update_fields=["image", "alt_text", "updated_at"])
        else:
            photo.delete()
        project.image, project.image_alt = new_cover, new_alt
        project.save(update_fields=["image", "image_alt", "updated_at"])
    audit.log("project.cover_changed", f"Changed the cover image of {project.name}", request=request, target=project)
    messages.success(request, "Cover image updated.")
    return _back_to_editor(project)


@dashboard_view("realty.change_project")
@require_POST
def project_image_move(request, slug, image_pk):
    project = _editable_project(request, slug)
    if is_redirect(project):
        return project
    gallery = list(project.gallery.all())
    index = next((i for i, p in enumerate(gallery) if p.pk == image_pk), None)
    if index is None:
        raise PermissionDenied
    target = index - 1 if request.POST.get("direction") == "up" else index + 1
    if 0 <= target < len(gallery):
        gallery[index], gallery[target] = gallery[target], gallery[index]
        for order, photo in enumerate(gallery, start=1):
            photo.display_order = order
        ProjectImage.objects.bulk_update(gallery, ["display_order"])
        messages.success(request, "Image order updated.")
    return _back_to_editor(project)


FLOORPLAN_FORM_SESSION = "crm_floorplan_form"


def _pop_floorplan_form(request):
    """Rebuild a bound FloorPlanForm after PRG redirect (files cannot be restored)."""
    payload = request.session.pop(FLOORPLAN_FORM_SESSION, None)
    if not payload:
        return None, False
    form = FloorPlanForm(payload.get("data") or None, prefix="fp")
    form.is_valid()
    return form, True


@dashboard_view("realty.change_project")
@require_http_methods(["GET", "POST"])
def floorplan_add(request, slug):
    project = _editable_project(request, slug, viewname="crm:floorplan_add")
    if is_redirect(project):
        return project
    # Tabs use ?section=… relative links. If a failed POST left the browser on this
    # URL, a later GET must not 405 — send them back to the editor.
    if request.method == "GET":
        return _editor_redirect(project, "floorplans")
    form = FloorPlanForm(request.POST, request.FILES, prefix="fp")
    if not form.is_valid():
        msg = "The floor plan was not added. Please fix the highlighted fields."
        if request.FILES:
            msg += " Choose the image again before saving."
        messages.error(request, msg)
        request.session[FLOORPLAN_FORM_SESSION] = {"data": request.POST.dict()}
        return _editor_redirect(project, "floorplans")
    try:
        plan = form.save(commit=False)
        plan.project = project
        plan.display_order = (project.floor_plans.order_by("-display_order").values_list("display_order", flat=True).first() or 0) + 1
        plan.save()
    except (DatabaseError, OSError):
        logger.exception("Floor plan upload failed")
        messages.error(request, "The floor plan could not be saved because the upload failed. Try a smaller image.")
        return _back_to_editor(project, "floor-plans")
    if plan.image:
        _warm_later([plan.image])
    audit.log("project.floorplan_added", f"Added floor plan {plan.title or plan.configuration} to {project.name}",
              request=request, target=project)
    messages.success(request, f"Floor plan “{plan.title or plan.configuration}” added.")
    return _back_to_editor(project, "floor-plans")


@dashboard_view("realty.change_project")
@require_POST
def floorplan_delete(request, slug, plan_pk):
    project = _editable_project(request, slug)
    if is_redirect(project):
        return project
    plan = get_object_or_404(FloorPlan, pk=plan_pk, project=project)
    image = plan.image
    label = plan.title or plan.configuration
    plan.delete()
    _delete_file_if_unused(image)
    audit.log("project.floorplan_removed", f"Removed floor plan {label} from {project.name}", request=request, target=project)
    messages.success(request, f"Floor plan “{label}” removed.")
    return _back_to_editor(project, "floor-plans")


@dashboard_view("realty.change_project")
@require_POST
def project_status(request, slug):
    project = _editable_project(request, slug)
    if is_redirect(project):
        return project
    form = StatusActionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Unknown publication action.")
        return _back_to_editor(project, "publication")
    try:
        text = transition(project, form.cleaned_data["action"], request.user, form.cleaned_data["note"], request=request)
    except PermissionError:
        audit.log("security.permission_denied", f"Blocked {form.cleaned_data['action']} on {project.name}",
                  request=request, target=project, security=True)
        raise PermissionDenied("Only authorised reviewers can do this.")
    except WorkflowError as exc:
        messages.error(request, str(exc))
        return _back_to_editor(project, "publication")
    messages.success(request, text)
    return _back_to_editor(project, "publication")


@dashboard_view("realty.change_project")
@require_POST
def project_archive(request, slug):
    """Older one-click archive / restore endpoint, now routed through the workflow."""
    project = _editable_project(request, slug)
    if is_redirect(project):
        return project
    action = "restore" if project.publication_status == Project.ARCHIVED else "archive"
    try:
        text = transition(project, action, request.user, request=request)
    except (WorkflowError, PermissionError) as exc:
        messages.error(request, str(exc) or "You cannot do that.")
        return _back_to_editor(project, "publication")
    messages.success(request, text)
    return redirect("crm:project_edit", slug=project.slug) if action == "restore" else redirect("crm:project_list")


@dashboard_view("realty.delete_project")
@require_POST
def project_delete(request, slug):
    """Permanently remove a property from the dashboard and the public website."""
    from .slug_urls import is_redirect

    if _seo_only(request.user):
        raise PermissionDenied
    project = _resolve_project(request, slug, viewname="crm:project_delete")
    if is_redirect(project):
        return project
    label = _purge_project(project, request=request, user=request.user)
    messages.success(request, f"Property “{label}” deleted. It is no longer on the website or in this list.")
    return redirect("crm:project_list")


@dashboard_view("realty.change_project")
@require_POST
def project_bulk(request):
    """Apply one workflow action (or delete) to the selected properties. Permissions still apply to each row."""
    if _seo_only(request.user):
        raise PermissionDenied
    action = request.POST.get("action", "")
    raw_ids = request.POST.getlist("ids")
    ids = []
    for raw in raw_ids[:50]:
        if str(raw).isdigit():
            ids.append(int(raw))
    if not ids:
        messages.error(request, "Select at least one property first.")
        return redirect("crm:project_list")
    status = request.POST.get("next_status", "active")
    if status not in ("active", Project.DRAFT, Project.PENDING, Project.PUBLISHED, Project.ARCHIVED):
        status = "active"
    redirect_to = reverse("crm:project_list") + f"?status={status}"

    if action == "delete":
        if not request.user.has_perm("realty.delete_project"):
            audit.log("security.permission_denied", "Blocked bulk delete on properties", request=request, security=True)
            raise PermissionDenied("You cannot delete properties.")
        done = []
        for project in Project.objects.filter(pk__in=ids):
            done.append(_purge_project(project, request=request, user=request.user))
        if done:
            messages.success(
                request,
                f"{len(done)} propert{'ies' if len(done) != 1 else 'y'} deleted from the website and dashboard.",
            )
        else:
            messages.error(request, "None of the selected properties could be deleted.")
        return redirect(redirect_to)

    if action not in TRANSITIONS:
        messages.error(request, "Choose a valid bulk action.")
        return redirect("crm:project_list")
    _sources, _target, perm, _label = TRANSITIONS[action]
    if not request.user.has_perm(perm):
        audit.log("security.permission_denied", f"Blocked bulk {action} on properties", request=request, security=True)
        raise PermissionDenied("You cannot run that action.")
    done, skipped = [], []
    for project in Project.objects.filter(pk__in=ids):
        try:
            transition(project, action, request.user, request=request)
        except WorkflowError as exc:
            skipped.append(f"{project.name}: {exc}")
        else:
            done.append(project.name)
    if done:
        messages.success(request, f"{len(done)} propert{'ies' if len(done) != 1 else 'y'} updated.")
    if skipped:
        messages.warning(request, "Skipped — " + " ".join(skipped[:8]))
    if not done and not skipped:
        messages.error(request, "None of the selected properties could be updated.")
    return redirect(redirect_to)


@dashboard_view("realty.view_project")
def project_history(request, slug):
    from .slug_urls import is_redirect

    project = _resolve_project(
        request,
        slug,
        viewname="crm:project_history",
    )
    if is_redirect(project):
        return project
    # Prefer history queryset with status_changed_by when available.
    project = get_object_or_404(
        Project.objects.select_related("builder", "location", "status_changed_by"),
        pk=project.pk,
    )
    content_type = ContentType.objects.get_for_model(Project)
    return render(request, "crm/catalog/property_history.html", {
        "project": project,
        "changes": project.status_changes.select_related("changed_by")[:40],
        "logs": AuditLog.objects.filter(target_type=content_type, target_id=project.pk).select_related("actor")[:80],
    })


@dashboard_view("realty.change_project")
def project_site(request, slug):
    """Towers, public inventory, master plan and construction updates for the project page."""
    from .slug_urls import is_redirect

    if _seo_only(request.user):
        raise PermissionDenied
    project = _resolve_project(request, slug, viewname="crm:project_site")
    if is_redirect(project):
        return project
    action = request.POST.get("action", "") if request.method == "POST" else ""
    site_form = ProjectSiteForm(request.POST if action == "details" else None, request.FILES if action == "details" else None, instance=project, prefix="site")
    tower_form = TowerForm(request.POST if action == "tower" else None, prefix="tower")
    unit_form = UnitForm(request.POST if action == "unit" else None, project=project, prefix="unit")
    update_form = ConstructionUpdateForm(request.POST if action == "update" else None, request.FILES if action == "update" else None, prefix="update")

    if action == "details" and site_form.is_valid():
        site_form.save()
        audit.log("project.site", f"Updated site details for {project.name}", request=request, target=project)
        messages.success(request, "Project site details saved.")
        return redirect("crm:project_site", slug=project.slug)
    if action == "tower" and tower_form.is_valid():
        tower = tower_form.save(commit=False)
        tower.project = project
        try:
            with transaction.atomic():
                tower.save()
        except IntegrityError:
            tower_form.add_error("name", "This project already has a tower with that name.")
        else:
            audit.log("project.tower_added", f"Added tower {tower.name} to {project.name}", request=request, target=project)
            messages.success(request, f"Tower “{tower.name}” added.")
            return redirect("crm:project_site", slug=project.slug)
    if action == "unit" and unit_form.is_valid():
        unit = unit_form.save(commit=False)
        unit.project = project
        try:
            with transaction.atomic():
                unit.save()
        except IntegrityError:
            unit_form.add_error("unit_number", "That unit number is already used in this tower.")
        else:
            audit.log("project.unit_added", f"Added unit {unit.unit_number} to {project.name}", request=request, target=project)
            messages.success(request, f"Unit {unit.unit_number} added. It stays hidden until you mark it public.")
            return redirect("crm:project_site", slug=project.slug)
    if action == "update" and update_form.is_valid():
        update = update_form.save(commit=False)
        update.project = project
        update.save()
        audit.log("project.update_added", f"Added construction update “{update.title}” to {project.name}", request=request, target=project)
        messages.success(request, "Construction update added. It appears on the website only if you marked it published.")
        return redirect("crm:project_site", slug=project.slug)
    if action in ("tower_delete", "unit_delete", "update_delete"):
        model = {"tower_delete": Tower, "unit_delete": InventoryUnit, "update_delete": ConstructionUpdate}[action]
        row = get_object_or_404(model, pk=request.POST.get("row", 0), project=project)
        label = str(row)
        row.delete()
        audit.log("project.site_removed", f"Removed {label}", request=request, target=project)
        messages.success(request, "Removed.")
        return redirect("crm:project_site", slug=project.slug)
    if request.method == "POST" and action in ("details", "tower", "unit", "update"):
        messages.error(request, "Nothing was saved. Please fix the highlighted fields.")

    return render(request, "crm/catalog/project_site.html", {
        "project": project,
        "site_form": site_form,
        "tower_form": tower_form,
        "unit_form": unit_form,
        "update_form": update_form,
        "towers": project.towers.all(),
        "units": project.units.select_related("tower"),
        "updates": project.construction_updates.all(),
        "public_project_url": reverse("project_page", kwargs={"slug": project.slug}) + ("" if project.publication_status == Project.PUBLISHED else "?preview=1"),
    })
