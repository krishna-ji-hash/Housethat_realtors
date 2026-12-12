"""Read-only Phase 3 content inventory export. Does not modify records."""
from __future__ import annotations

import hashlib
import json
import os
import sys
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
sys.path.insert(0, r"D:\Housethat-Realtors")

import django

django.setup()

from django.conf import settings
from django.db.models import Count

from realty.models import (
    AmenityCatalog,
    Article,
    Builder,
    CompanyPage,
    FloorPlan,
    Location,
    LocationFAQ,
    LocationImage,
    Project,
    ProjectAmenity,
    ProjectImage,
    ProjectPlacement,
    ProjectSpecification,
    SiteSection,
    SiteSetting,
    TeamMember,
    Testimonial,
)

OUT = Path(__file__).resolve().parent


def _jsonable(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, Path):
        return str(value)
    return value


def classify_text(value, *, required=False, min_len=1):
    text = (value or "").strip() if isinstance(value, str) else value
    if text is None or text == "" or text is False:
        return "Missing" if required else "Not applicable" if not required else "Missing"
    if isinstance(text, str):
        if len(text) < min_len:
            return "Incomplete"
        low = text.lower()
        if any(x in low for x in ("lorem ipsum", "placeholder", "todo", "tbd", "coming soon")):
            return "Requires verification"
        return "Available"
    return "Available"


def classify_file(field):
    if not field:
        return "Missing", ""
    name = getattr(field, "name", "") or ""
    if not name:
        return "Missing", ""
    path = Path(settings.MEDIA_ROOT) / name
    if not path.exists():
        return "Invalid", name
    return "Available", name


def classify_number(value, *, required=False, zero_ok=False):
    if value is None:
        return "Missing" if required else "Not applicable"
    try:
        num = Decimal(str(value))
    except Exception:
        return "Invalid"
    if num == 0 and not zero_ok:
        return "Incomplete" if required else "Requires verification"
    return "Available"


def media_exists(name: str) -> bool:
    if not name:
        return False
    return (Path(settings.MEDIA_ROOT) / name).exists()


def sha256_file(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def export_projects():
    rows = []
    for p in Project.objects.select_related("builder", "location").prefetch_related(
        "placements", "gallery", "floor_plans", "project_amenities", "specifications"
    ).order_by("name"):
        cover_status, cover_name = classify_file(p.image)
        brochure_status, brochure_name = classify_file(getattr(p, "brochure", None))
        images = list(p.gallery.all())
        floor_plans = list(p.floor_plans.all())
        amenities = list(p.project_amenities.all())
        specs = list(p.specifications.all())
        placements = [
            {"section": pl.section, "enabled": pl.is_enabled, "priority": pl.priority}
            for pl in p.placements.all()
        ]
        gallery_ok = sum(1 for im in images if media_exists(im.image.name if im.image else ""))
        gallery_broken = sum(1 for im in images if im.image and not media_exists(im.image.name))
        master = [im for im in images if (im.category or "") == "masterplan"]
        fields = {
            "name": classify_text(p.name, required=True),
            "slug": classify_text(p.slug, required=True),
            "builder": "Available" if p.builder_id else "Missing",
            "location": "Available" if p.location_id else "Missing",
            "sector": "Available" if p.location_id else "Missing",
            "property_type": classify_text(p.property_type, required=True),
            "category_transaction": classify_text(p.category, required=True),
            "construction_status": classify_text(p.status, required=True),
            "rera_number": classify_text(p.rera_number, required=False),
            "rera_verified_at": "Available" if p.rera_verified_at else ("Requires verification" if (p.rera_number or "").strip() else "Not applicable"),
            "configuration_bhk": classify_text(p.bhk, required=True),
            "area_sqft": classify_number(p.area_sqft, required=False, zero_ok=False),
            "price_from": classify_number(p.price_from, required=True),
            "possession_date": "Available" if p.possession_date else "Missing",
            "possession_note": classify_text(p.possession_note, required=False),
            "publication_status": classify_text(p.publication_status or ("published" if p.is_published else "draft"), required=True),
            "cover_image": cover_status,
            "gallery_images": "Available" if gallery_ok else ("Invalid" if gallery_broken else "Missing"),
            "floor_plans": "Available" if floor_plans else "Missing",
            "master_plan": "Available" if master else "Missing",
            "brochure": brochure_status,
            "amenities": "Available" if amenities else "Missing",
            "description": classify_text(p.description, required=False, min_len=40),
            "short_description": classify_text(p.short_description, required=False, min_len=20),
            "seo_title": classify_text(p.seo_title, required=False),
            "seo_description": classify_text(p.seo_description, required=False),
            "highlights_specs": "Available" if specs else "Missing",
        }
        missing_required = [k for k, v in fields.items() if v in {"Missing", "Invalid"} and k in {
            "name", "slug", "builder", "location", "property_type", "category_transaction",
            "construction_status", "configuration_bhk", "price_from", "publication_status", "cover_image",
        }]
        # Cover not strictly DB-required but publication readiness needs it
        completeness = "COMPLETE AND VERIFIED"
        if any(v == "Invalid" for v in fields.values()):
            completeness = "PARTIALLY COMPLETE"
        if missing_required or fields["description"] in {"Missing", "Incomplete"} or fields["cover_image"] == "Missing":
            completeness = "PARTIALLY COMPLETE"
        if fields["rera_number"] == "Available" and fields["rera_verified_at"] == "Requires verification":
            completeness = "CONTENT AVAILABLE BUT REQUIRES VERIFICATION"
        if p.publication_status == Project.DRAFT or not p.is_published:
            if completeness.startswith("COMPLETE"):
                completeness = "PARTIALLY COMPLETE"

        rows.append({
            "id": p.pk,
            "name": p.name,
            "slug": p.slug,
            "builder": p.builder.name if p.builder_id else "",
            "location": p.location.name if p.location_id else "",
            "city": p.location.city if p.location_id else "",
            "property_type": p.property_type,
            "category": p.category,
            "status": p.status,
            "rera_number": p.rera_number,
            "rera_verified_at": _jsonable(p.rera_verified_at),
            "bhk": p.bhk,
            "area_sqft": _jsonable(p.area_sqft),
            "price_from": _jsonable(p.price_from),
            "possession_date": _jsonable(p.possession_date),
            "possession_note": p.possession_note,
            "publication_status": p.publication_status,
            "is_published": p.is_published,
            "featured": p.featured,
            "archived_at": _jsonable(p.archived_at),
            "short_description": p.short_description,
            "description_len": len((p.description or "").strip()),
            "cover": cover_name,
            "brochure": brochure_name,
            "image_count": len(images),
            "image_files_ok": gallery_ok,
            "image_files_broken": gallery_broken,
            "floor_plan_count": len(floor_plans),
            "amenity_count": len(amenities),
            "amenity_kinds": [a.kind for a in amenities],
            "spec_count": len(specs),
            "placements": placements,
            "seo_title": p.seo_title,
            "seo_description": p.seo_description,
            "focus_keyword": p.focus_keyword,
            "canonical_url": p.canonical_url,
            "field_status": fields,
            "completeness": completeness,
            "crm_edit_url": f"/dashboard/projects/{p.slug}/",
        })
    return rows


def export_builders():
    rows = []
    for b in Builder.objects.annotate(project_count=Count("projects")).order_by("name"):
        logo_s, logo_n = classify_file(b.logo)
        cover_s, cover_n = classify_file(b.cover)
        rows.append({
            "id": b.pk,
            "name": b.name,
            "slug": b.slug,
            "is_published": b.is_published,
            "is_featured": b.is_featured,
            "tagline": b.tagline,
            "about_len": len((b.about or "").strip()),
            "website": b.website,
            "years_in_business": b.years_in_business,
            "projects_delivered": b.projects_delivered,
            "homes_delivered": b.homes_delivered,
            "stats_source": b.stats_source,
            "highlights_len": len((b.highlights or "").strip()),
            "logo": logo_n,
            "logo_status": logo_s,
            "cover": cover_n,
            "cover_status": cover_s,
            "seo_title": b.seo_title,
            "seo_description": b.seo_description,
            "associated_projects": b.project_count,
            "field_status": {
                "name": classify_text(b.name, required=True),
                "logo": logo_s,
                "cover": cover_s,
                "about": classify_text(b.about, required=False, min_len=40),
                "years_in_business": "Available" if b.years_in_business is not None else "Missing",
                "projects_delivered": "Available" if b.projects_delivered is not None else "Missing",
                "stats_source": classify_text(b.stats_source, required=False) if b.years_in_business or b.projects_delivered else "Not applicable",
                "seo_title": classify_text(b.seo_title, required=False),
                "seo_description": classify_text(b.seo_description, required=False),
            },
            "crm_edit_url": f"/dashboard/builders/{b.slug}/",
        })
    return rows


def export_locations():
    rows = []
    for loc in Location.objects.annotate(project_count=Count("projects")).order_by("display_order", "name"):
        img_s, img_n = classify_file(loc.image)
        gallery = list(LocationImage.objects.filter(location=loc))
        faqs = list(LocationFAQ.objects.filter(location=loc))
        rows.append({
            "id": loc.pk,
            "name": loc.name,
            "slug": loc.slug,
            "city": loc.city,
            "state": loc.state,
            "is_featured": loc.is_featured,
            "display_order": loc.display_order,
            "hero_title": loc.hero_title,
            "summary": loc.summary,
            "about_len": len((loc.about or "").strip()),
            "highlights_len": len((loc.highlights or "").strip()),
            "reasons_len": len((loc.reasons or "").strip()),
            "infrastructure_len": len((loc.infrastructure or "").strip()),
            "landmarks_len": len((loc.landmarks or "").strip()),
            "image": img_n,
            "image_status": img_s,
            "gallery_count": len(gallery),
            "faq_count": len(faqs),
            "seo_title": loc.seo_title,
            "seo_description": loc.seo_description,
            "canonical_url": loc.canonical_url,
            "project_count": loc.project_count,
            "section_flags": {
                "show_overview": loc.show_overview,
                "show_advantages": loc.show_advantages,
                "show_connectivity": loc.show_connectivity,
                "show_infrastructure": loc.show_infrastructure,
                "show_landmarks": loc.show_landmarks,
                "show_projects": loc.show_projects,
                "show_gallery": loc.show_gallery,
                "show_faqs": loc.show_faqs,
            },
            "sections_order": loc.sections_order,
            "field_status": {
                "name": classify_text(loc.name, required=True),
                "hero_title": classify_text(loc.hero_title, required=False),
                "about": classify_text(loc.about, required=False, min_len=40),
                "highlights": classify_text(loc.highlights, required=False),
                "reasons": classify_text(loc.reasons, required=False),
                "infrastructure": classify_text(loc.infrastructure, required=False),
                "landmarks": classify_text(loc.landmarks, required=False),
                "hero_image": img_s,
                "gallery": "Available" if gallery else "Missing",
                "seo_title": classify_text(loc.seo_title, required=False),
                "seo_description": classify_text(loc.seo_description, required=False),
            },
            "crm_edit_url": f"/dashboard/locations/{loc.slug}/",
        })
    return rows


def export_articles():
    rows = []
    for a in Article.objects.select_related("insight_category").prefetch_related("slides").order_by("-updated_at"):
        cover_s, cover_n = classify_file(a.image)
        banner_s, banner_n = classify_file(a.banner_image)
        fmt = a.format or ""
        is_story = fmt == Article.STORY or (a.category or "") == "Web Stories"
        slides = list(a.slides.all())
        slide_images_ok = 0
        slide_images_missing = 0
        for sl in slides:
            img = getattr(sl, "image", None)
            if img and img.name:
                if media_exists(img.name):
                    slide_images_ok += 1
                else:
                    slide_images_missing += 1
            else:
                slide_images_missing += 1
        rows.append({
            "id": a.pk,
            "title": a.title,
            "slug": a.slug,
            "format": fmt,
            "is_story": is_story,
            "category": a.category,
            "insight_category": a.insight_category.name if a.insight_category_id else "",
            "excerpt_len": len((a.excerpt or "").strip()),
            "body_len": len((a.body or "").strip()),
            "status": a.status,
            "published": a.published,
            "published_at": _jsonable(a.published_at),
            "author_name": a.author_name or "",
            "author_role": a.author_role or "",
            "author_bio_len": len((a.author_bio or "").strip()),
            "cover": cover_n,
            "cover_status": cover_s,
            "banner": banner_n,
            "banner_status": banner_s,
            "seo_title": a.seo_title,
            "seo_description": a.seo_description,
            "slide_count": len(slides),
            "slide_images_ok": slide_images_ok,
            "slide_images_missing": slide_images_missing,
            "crm_hint": "CRM → Insights and Blogs → Blogs / Web Stories",
        })
    return rows


def export_testimonials():
    rows = []
    for t in Testimonial.objects.all().order_by("pk"):
        photo_s, photo_n = classify_file(getattr(t, "photo", None) or getattr(t, "image", None))
        rows.append({
            "id": t.pk,
            "name": getattr(t, "name", "") or getattr(t, "client_name", ""),
            "is_approved": getattr(t, "is_approved", False),
            "is_published": getattr(t, "is_published", getattr(t, "is_approved", False)),
            "quote_len": len((getattr(t, "quote", "") or getattr(t, "body", "") or "").strip()),
            "photo": photo_n,
            "photo_status": photo_s,
            "rating": getattr(t, "rating", None),
        })
    return rows


def export_company():
    page = CompanyPage.load()
    setting = SiteSetting.load()
    sections = list(SiteSection.objects.all().values("key", "title", "is_enabled"))
    team = []
    for member in page.team.all() if hasattr(page, "team") else TeamMember.objects.all():
        team.append({
            "id": member.pk,
            "name": getattr(member, "name", ""),
            "role": getattr(member, "role", "") or getattr(member, "title", ""),
            "is_published": getattr(member, "is_published", True),
        })
    company_fields = {
        "who_we_are_len": len((page.who_we_are or "").strip()),
        "mission": (page.mission or "").strip(),
        "vision": (page.vision or "").strip(),
        "disclaimer_len": len((page.disclaimer_body or "").strip()),
        "privacy_len": len((page.privacy_body or "").strip()),
        "terms_len": len((page.terms_body or "").strip()),
        "about_seo_title": page.about_seo_title,
        "contact_seo_title": page.contact_seo_title,
        "office_hours": page.office_hours,
    }
    # SiteSetting: dump non-sensitive string fields present
    setting_data = {}
    for f in setting._meta.get_fields():
        if not hasattr(f, "attname"):
            continue
        name = f.attname
        if name in {"id", "pk", "created_at", "updated_at"}:
            continue
        try:
            val = getattr(setting, name)
        except Exception:
            continue
        if callable(val):
            continue
        if isinstance(val, (str, int, bool, type(None))):
            # never dump secrets-looking keys with long values in clear if named secret/key/password
            low = name.lower()
            if any(x in low for x in ("secret", "password", "token", "api_key")):
                setting_data[name] = "***redacted***" if val else ""
            else:
                setting_data[name] = val if not isinstance(val, str) else val[:300]
    return {
        "company_page": company_fields,
        "site_setting": setting_data,
        "site_sections": sections,
        "team_members": team,
    }


def export_amenities():
    catalog = []
    for a in AmenityCatalog.objects.all().order_by("name"):
        catalog.append({
            "id": a.pk,
            "name": a.name,
            "kind": a.kind,
            "is_active": a.is_active,
            "icon": getattr(a, "icon", "") or "",
        })
    project_amenities = list(
        ProjectAmenity.objects.values("kind").annotate(c=Count("id")).order_by("kind")
    )
    return {"catalog": catalog, "project_amenity_kinds": project_amenities}


def export_media_audit(projects, builders, locations, articles):
    media_root = Path(settings.MEDIA_ROOT)
    referenced = set()
    broken = []
    records = []

    def track(module, record_id, name, field, file_name):
        if not file_name:
            return
        referenced.add(file_name.replace("\\", "/"))
        exists = media_exists(file_name)
        path = media_root / file_name
        size = path.stat().st_size if exists else 0
        records.append({
            "module": module,
            "record_id": record_id,
            "record_name": name,
            "field": field,
            "path": file_name,
            "exists": exists,
            "bytes": size,
        })
        if not exists:
            broken.append({"module": module, "record": name, "field": field, "path": file_name})

    for p in projects:
        track("project", p["id"], p["name"], "cover", p.get("cover"))
        track("project", p["id"], p["name"], "brochure", p.get("brochure"))
    for b in builders:
        track("builder", b["id"], b["name"], "logo", b.get("logo"))
        track("builder", b["id"], b["name"], "cover", b.get("cover"))
    for loc in locations:
        track("location", loc["id"], loc["name"], "image", loc.get("image"))
    for a in articles:
        track("article", a["id"], a["title"], "cover", a.get("cover"))
        track("article", a["id"], a["title"], "banner", a.get("banner"))

    # Project images / floor plans
    for im in ProjectImage.objects.select_related("project"):
        track("project_image", im.pk, im.project.name if im.project_id else "", "image", im.image.name if im.image else "")
    for fp in FloorPlan.objects.select_related("project"):
        track("floor_plan", fp.pk, fp.project.name if fp.project_id else "", "image", fp.image.name if fp.image else "")

    # Hash scan for duplicates among existing files under media (sample all files)
    hashes = defaultdict(list)
    unreferenced = []
    total_files = 0
    oversized = []
    for path in media_root.rglob("*"):
        if not path.is_file():
            continue
        total_files += 1
        rel = str(path.relative_to(media_root)).replace("\\", "/")
        digest = sha256_file(path)
        if digest:
            hashes[digest].append(rel)
        size = path.stat().st_size
        if size >= 2_500_000:
            oversized.append({"path": rel, "bytes": size, "mb": round(size / 1024 / 1024, 2)})
        if rel not in referenced:
            unreferenced.append(rel)

    duplicates = {h: paths for h, paths in hashes.items() if len(paths) > 1}
    return {
        "referenced_records": records,
        "broken_references": broken,
        "total_media_files": total_files,
        "unreferenced_count": len(unreferenced),
        "unreferenced_sample": unreferenced[:80],
        "duplicate_hash_groups": len(duplicates),
        "duplicate_samples": list(duplicates.values())[:20],
        "oversized_ge_2_5mb": oversized[:50],
        "oversized_count": len(oversized),
    }


def export_placements(projects):
    by_section = defaultdict(list)
    for p in projects:
        for pl in p["placements"]:
            if pl["enabled"]:
                by_section[pl["section"]].append({
                    "project": p["name"],
                    "slug": p["slug"],
                    "priority": pl["priority"],
                    "publication_status": p["publication_status"],
                    "is_published": p["is_published"],
                })
    for section in by_section:
        by_section[section].sort(key=lambda x: (x["priority"], x["project"]))
    return dict(by_section)


def main():
    projects = export_projects()
    builders = export_builders()
    locations = export_locations()
    articles = export_articles()
    testimonials = export_testimonials()
    company = export_company()
    amenities = export_amenities()
    placements = export_placements(projects)
    media = export_media_audit(projects, builders, locations, articles)

    counts = {
        "projects_total": len(projects),
        "projects_published": sum(1 for p in projects if p["publication_status"] == "published" and p["is_published"] and not p["archived_at"]),
        "projects_draft": sum(1 for p in projects if p["publication_status"] == "draft" or not p["is_published"]),
        "projects_pending": sum(1 for p in projects if p["publication_status"] == "pending"),
        "projects_archived": sum(1 for p in projects if p["publication_status"] == "archived" or p["archived_at"]),
        "builders": len(builders),
        "locations": len(locations),
        "articles": sum(1 for a in articles if not a["is_story"]),
        "web_stories": sum(1 for a in articles if a["is_story"]),
        "testimonials": len(testimonials),
        "testimonials_approved": sum(1 for t in testimonials if t["is_approved"]),
        "amenity_catalog": len(amenities["catalog"]),
    }

    payload = {
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "counts": counts,
        "projects": projects,
        "builders": builders,
        "locations": locations,
        "articles": articles,
        "testimonials": testimonials,
        "company": company,
        "amenities": amenities,
        "placements": placements,
        "media": media,
    }
    (OUT / "phase3_audit.json").write_text(json.dumps(payload, indent=2, default=_jsonable), encoding="utf-8")
    print(json.dumps({"ok": True, "counts": counts, "out": str(OUT / "phase3_audit.json")}, indent=2))


if __name__ == "__main__":
    main()
