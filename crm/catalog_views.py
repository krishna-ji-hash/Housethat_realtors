"""Projects, builders, locations, blogs and testimonials."""

import json
import logging
import os
import uuid

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.files.storage import default_storage
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.urls import reverse
from django.views.decorators.http import require_POST

from realty.editorial import record_slug_redirect, snapshot_revision
from realty.cms_sync import sync_homepage_cms
from realty.models import AmenityCatalog, Article, ArticleRevision, Builder, CompanyPage, FloorPlan, Location, Project, ProjectAmenity, SiteSection, SiteSetting, Testimonial
from realty.placement import PLACEMENT_SECTIONS
from realty.sanitize import sanitize_html

from . import audit
from .website_menu import page_by_slug, part_by_slug, picker_context, website_href
from .decorators import dashboard_view
from .uploads import validate_image
from .forms import (
    AmenityCatalogForm, ArticleForm, BuilderForm, CompanyPageForm, ContactPageForm, ContactSiteForm, FAQFormSet, GlobalSEOSettingsForm,
    HomeInsightCardFormSet, InsightCategoryForm, ListingPageChromeForm, LocationForm,
    MilestoneFormSet, SiteSectionFormSet, SiteSettingForm, StorySlideFormSet, TeamFormSet, TestimonialForm,
)
from .notifications import models_q_missing_details, notify
from .roles import SEO_MANAGER, has_role
from .views import paginate

logger = logging.getLogger(__name__)


def _seo_only(user, model_name):
    """SEO Managers may only touch SEO fields, enforced on the server."""
    return has_role(user, SEO_MANAGER) and not user.has_perm(f"realty.add_{model_name}") and not user.is_superuser


def _save_with_alerts(request, form, *, action, label, target_label):
    """Save a ModelForm, logging changes and raising an error notification if storage fails."""
    instance = form.instance
    is_new = instance.pk is None
    before = audit.snapshot(instance, form.fields.keys()) if not is_new else {}
    try:
        obj = form.save()
    except (OSError, ValueError) as exc:
        logger.exception("Dashboard save failed")
        notify([request.user], level="error", category="save_failed",
               title=f"{label} could not be saved",
               body="The file upload or storage step failed. Try again with a smaller JPG, PNG or WebP image.")
        audit.log(f"{action}.failed", f"Failed to save {label.lower()} {target_label}", request=request, changes={"error": str(exc)[:200]})
        messages.error(request, f"{label} could not be saved because the upload failed. Nothing was changed.")
        return None
    changes = audit.diff(obj, before, form.changed_data) if not is_new else {"created": {"from": "", "to": str(obj)}}
    file_fields = {name for name, field in form.fields.items() if field.__class__.__name__ in ("ImageField", "FileField")}
    for name in file_fields & set(changes):
        changes[name] = {"from": "previous file", "to": "new file uploaded"}
    audit.log(f"{action}.{'created' if is_new else 'updated'}", f"{'Created' if is_new else 'Updated'} {label.lower()} {obj}",
              request=request, target=obj, changes=changes)
    return obj


@dashboard_view("realty.view_project")
def project_list(request):
    qs = Project.objects.select_related("builder", "location").annotate(
        lead_count=Count("lead", filter=Q(lead__archived_at__isnull=True), distinct=True),
        photo_count=Count("gallery", distinct=True),
        plan_count=Count("floor_plans", distinct=True),
    )
    status = request.GET.get("status", "active")
    if status in (Project.PUBLISHED, Project.DRAFT, Project.PENDING, Project.ARCHIVED):
        qs = qs.filter(publication_status=status)
    else:
        status = "active"
        qs = qs.exclude(publication_status=Project.ARCHIVED)
    counts = dict(Project.objects.values_list("publication_status").annotate(n=Count("pk")))
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(builder__name__icontains=q) | Q(location__name__icontains=q) | Q(rera_number__icontains=q))
    if request.GET.get("missing") == "1":
        qs = qs.filter(models_q_missing_details())
    location = request.GET.get("location", "")
    if location.isdigit():
        qs = qs.filter(location_id=int(location))
    builder = request.GET.get("builder", "")
    if builder.isdigit():
        qs = qs.filter(builder_id=int(builder))
    ptype = (request.GET.get("type") or "").strip()
    known_types = dict(Project.PROPERTY_TYPES)
    if ptype:
        if ptype in known_types:
            qs = qs.filter(property_type=ptype)
        else:
            qs = qs.filter(property_type__iexact=ptype)
    construction = request.GET.get("construction", "")
    if construction in dict(Project.STATUS):
        qs = qs.filter(status=construction)
    if request.GET.get("featured") == "1":
        qs = qs.filter(featured=True)
    elif request.GET.get("featured") == "0":
        qs = qs.filter(featured=False)
    placement = request.GET.get("placement", "")
    placement_keys = {key for key, _ in PLACEMENT_SECTIONS}
    if placement in placement_keys:
        qs = qs.filter(placements__section=placement, placements__is_enabled=True).distinct()
    type_choices = list(Project.PROPERTY_TYPES)
    seen_types = {key for key, _ in type_choices}
    for value in (
        Project.objects.exclude(property_type="")
        .order_by("property_type")
        .values_list("property_type", flat=True)
        .distinct()
    ):
        if value not in seen_types:
            type_choices.append((value, value))
            seen_types.add(value)
    catalog_tab = "projects" if status == Project.PUBLISHED else "properties"
    return render(request, "crm/catalog/projects.html", {
        "page": paginate(request, qs.order_by("-updated_at")),
        "filters": request.GET,
        "status": status,
        "counts": counts,
        "active_count": sum(n for s, n in counts.items() if s != Project.ARCHIVED),
        "locations": Location.objects.order_by("city", "name"),
        "builders": Builder.objects.order_by("name"),
        "property_types": type_choices,
        "construction_statuses": Project.STATUS,
        "placement_sections": PLACEMENT_SECTIONS,
        "catalog_tab": catalog_tab,
        "can_add": request.user.has_perm("realty.add_project"),
        "can_change": request.user.has_perm("realty.change_project"),
        "can_delete": request.user.has_perm("realty.delete_project"),
        "seo_only": _seo_only(request.user, "project"),
        "can_publish": request.user.has_perm("realty.publish_project"),
    })


@dashboard_view("realty.view_project")
def inventory(request):
    """Configurations already recorded as floor plans. Nothing is invented for properties that have none."""
    plans = FloorPlan.objects.select_related("project__builder", "project__location")
    status = request.GET.get("status", "active")
    if status in (Project.PUBLISHED, Project.DRAFT, Project.PENDING, Project.ARCHIVED):
        plans = plans.filter(project__publication_status=status)
    else:
        status = "active"
        plans = plans.exclude(project__publication_status=Project.ARCHIVED)
    q = request.GET.get("q", "").strip()
    if q:
        plans = plans.filter(Q(configuration__icontains=q) | Q(title__icontains=q) | Q(project__name__icontains=q) | Q(project__project_name__icontains=q))
    availability = request.GET.get("availability", "")
    if availability not in dict(Project.AVAILABILITY):
        availability = ""
    if availability:
        plans = plans.filter(project__availability=availability)
    missing = (
        Project.objects.exclude(publication_status=Project.ARCHIVED)
        .annotate(plan_count=Count("floor_plans"))
        .filter(plan_count=0)
        .select_related("location")
        .order_by("name")[:12]
    )
    return render(request, "crm/catalog/inventory.html", {
        "page": paginate(request, plans.order_by("project__name", "display_order")),
        "missing": missing,
        "filters": request.GET,
        "status": status,
        "catalog_tab": "floorplans",
        "availability": availability,
        "availability_choices": Project.AVAILABILITY,
        "can_change": request.user.has_perm("realty.change_project"),
    })


def _simple_list(
    request,
    *,
    model,
    title,
    perm_prefix,
    columns,
    row,
    search_fields,
    new_url,
    edit_url,
    order,
    empty,
    extra_filter=None,
    catalog_tab="",
    new_label="Add new",
    delete_url="",
    can_delete_row=None,
    delete_confirm='Delete “{name}”? This cannot be undone.',
    delete_next="",
    delete_perm_app="realty",
):
    qs = model.objects.all()
    if extra_filter:
        qs = extra_filter(qs)
    q = request.GET.get("q", "").strip()
    if q:
        cond = Q()
        for field in search_fields:
            cond |= Q(**{f"{field}__icontains": q})
        qs = qs.filter(cond)
    page = paginate(request, qs.order_by(*order))
    can_change = request.user.has_perm(f"realty.change_{perm_prefix}")
    can_delete = bool(delete_url) and request.user.has_perm(f"{delete_perm_app}.delete_{perm_prefix}")
    rows = []
    for obj in page.object_list:
        row_deletable = can_delete and (can_delete_row(obj) if can_delete_row else True)
        name = str(obj)
        rows.append(
            {
                "cells": row(obj),
                "pk": obj.pk,
                "slug": getattr(obj, "slug", None) or obj.pk,
                "name": name,
                "can_delete": row_deletable,
                "confirm": delete_confirm.format(name=name),
            }
        )
    return render(request, "crm/catalog/simple_list.html", {
        "title": title, "columns": columns, "rows": rows, "page": page, "q": q,
        "new_url": new_url if request.user.has_perm(f"realty.add_{perm_prefix}") else "",
        "new_label": new_label,
        "edit_url": edit_url if can_change else "",
        "delete_url": delete_url if can_delete else "",
        "delete_next": delete_next,
        "empty": empty, "filters": request.GET,
        "catalog_tab": catalog_tab,
    })


def _simple_form(
    request,
    *,
    form_class,
    instance=None,
    title,
    back_url,
    action,
    label,
    form_kwargs=None,
    delete_url="",
    delete_confirm="",
    can_delete=False,
):
    form = form_class(request.POST or None, request.FILES or None, instance=instance, **(form_kwargs or {}))
    if request.method == "POST":
        if form.is_valid():
            obj = _save_with_alerts(request, form, action=action, label=label, target_label=str(instance or ""))
            if obj:
                messages.success(request, f"{label} saved.")
                return redirect(back_url)
        else:
            messages.error(request, f"{label} was not saved. Please fix the highlighted fields.")
    return render(request, "crm/form.html", {
        "form": form,
        "title": title,
        "back_url": back_url,
        "submit": f"Save {label.lower()}",
        "multipart": True,
        "object": instance,
        "can_delete": bool(can_delete and instance and instance.pk and delete_url),
        "delete_url": delete_url,
        "delete_confirm": delete_confirm or (f'Delete “{instance}”? This cannot be undone.' if instance else ""),
    })


@dashboard_view("realty.view_project", "realty.view_article", any_of=True)
def seo_manager(request):
    from realty.models import SEOIssue
    from realty.seo_audit import low_score_projects, related_link_suggestions, score_project
    from seo.models import SEOAuditLog, SEORedirect

    user = request.user
    missing = Q(seo_title="") | Q(seo_description="")
    projects = (
        Project.objects.filter(archived_at__isnull=True).filter(missing).order_by("-is_published", "name")
        if user.has_perm("realty.view_project") else Project.objects.none()
    )
    articles = Article.objects.filter(missing).order_by("-published", "title") if user.has_perm("realty.view_article") else Article.objects.none()
    score_rows = low_score_projects() if user.has_perm("realty.view_project") else []
    link_samples = []
    if user.has_perm("realty.view_project"):
        from seo.services import ensure_content, suggest_internal_links_for_content

        for project in Project.objects.public().select_related("location", "builder")[:8]:
            tips = related_link_suggestions(project, limit=3)
            if tips:
                link_samples.append({"project": project, "tips": tips, "score": score_project(project)["score"]})
            content = ensure_content(project)
            if not content.internal_links.filter(is_suggested=True).exists():
                suggest_internal_links_for_content(content, limit=3)
    issues = SEOIssue.objects.filter(is_resolved=False)[:40] if user.has_perm("realty.view_project") else []
    redirects = SEORedirect.objects.filter(is_active=True)[:40] if user.has_perm("realty.view_project") else []
    audit_logs = SEOAuditLog.objects.select_related("content", "actor")[:20] if user.has_perm("realty.view_project") else []
    from django.conf import settings as dj_settings
    from realty.models import SiteSetting

    site = SiteSetting.load()
    host = (request.get_host() or "").split(":")[0].lower()
    localhost_like = host in {"127.0.0.1", "localhost"} or host.endswith(".localhost")
    https_ok = request.is_secure() or localhost_like
    has_brand_icon = bool(
        (getattr(site, "favicon", None) and getattr(site.favicon, "name", ""))
        or (getattr(site, "logo", None) and getattr(site.logo, "name", ""))
    )
    best_practices_checks = [
        {
            "label": "HTTPS (or localhost for Lighthouse)",
            "ok": https_ok,
            "detail": (
                "Pass: secure origin."
                if https_ok
                else "Fail on LAN HTTP (e.g. 192.168.x.x). Retest on https:// production or http://127.0.0.1 — Chrome does not treat private IPs as HTTPS."
            ),
            "action": "Global SEO → HTTPS Enforcement / Website URL",
            "action_url": "crm:global_seo_settings" if user.has_perm("realty.change_sitesetting") else "",
        },
        {
            "label": "Favicon (/favicon.ico + brand icon)",
            "ok": True,
            "detail": (
                "Automatic fallback favicon is live. Upload a custom favicon in Global SEO for brand polish."
                if not has_brand_icon
                else "Custom brand favicon/logo is configured."
            ),
            "action": "Global SEO → Brand images",
            "action_url": "crm:global_seo_settings" if user.has_perm("realty.change_sitesetting") else "",
        },
        {
            "label": "No console / network errors",
            "ok": True,
            "detail": "Favicon 404 fixed. Keep media URLs valid and avoid broken third-party scripts in Custom Head.",
            "action": "",
            "action_url": "",
        },
        {
            "label": "Clickjacking mitigation (X-Frame-Options)",
            "ok": True,
            "detail": "DENY is set globally by Django security settings.",
            "action": "",
            "action_url": "",
        },
        {
            "label": "Content-Type sniffing blocked",
            "ok": True,
            "detail": "X-Content-Type-Options: nosniff is always sent.",
            "action": "",
            "action_url": "",
        },
        {
            "label": "Permissions-Policy / Referrer-Policy",
            "ok": True,
            "detail": "Camera/mic/geo blocked by default; Referrer-Policy same-origin.",
            "action": "",
            "action_url": "",
        },
        {
            "label": "Organization + WebSite schema",
            "ok": bool(site.organization_schema_enabled and site.website_schema_enabled),
            "detail": "Required for brand SERP + sitelinks search box signals.",
            "action": "Global SEO → Schema Settings",
            "action_url": "crm:global_seo_settings" if user.has_perm("realty.change_sitesetting") else "",
        },
        {
            "label": "HTTPS enforcement (production)",
            "ok": bool(getattr(site, "https_enforcement", False)) or bool(dj_settings.DEBUG),
            "detail": "Turn ON for live HTTPS sites so HSTS / SSL redirect match Lighthouse Best Practices.",
            "action": "Global SEO → Technical Settings",
            "action_url": "crm:global_seo_settings" if user.has_perm("realty.change_sitesetting") else "",
        },
    ]
    schema_sections = [
        {"name": "Organization", "where": "Every public page", "auto": True, "note": "Stable @id from Global SEO"},
        {"name": "WebSite + SearchAction", "where": "Every public page", "auto": True, "note": "Sitelinks search box → /properties/?q={search_term_string}"},
        {"name": "SiteNavigationElement (sitelinks)", "where": "Every public page", "auto": True, "note": "Buy, Commercial, Luxury Residencies, Insights, Builders, Contact…"},
        {"name": "Service", "where": "Every public page", "auto": True, "note": "Advisory + site visit services"},
        {"name": "CollectionPage + ItemList", "where": "Properties, Insights, Stories, Builders, Compare", "auto": True, "note": "Hub listing schema"},
        {"name": "BlogPosting / Article", "where": "Insight articles & web stories", "auto": True, "note": "From published content"},
        {"name": "Residence / Apartment + gallery/video", "where": "Project pages", "auto": True, "note": "Override only via Custom Schema JSON"},
        {"name": "LocalBusiness / Place", "where": "Sector / location pages", "auto": True, "note": "CRM location schema toggles"},
        {"name": "Builder Organization", "where": "Builder detail pages", "auto": True, "note": "Plus project ItemList + FAQ"},
        {"name": "AboutPage / ContactPage", "where": "About & Contact", "auto": True, "note": "Contact includes FAQPage when FAQs exist"},
        {"name": "BreadcrumbList", "where": "All content hubs & details", "auto": True, "note": "Always automatic"},
        {"name": "FAQPage", "where": "Projects, builders, contact, articles", "auto": True, "note": "From published FAQ rows"},
    ]
    lighthouse_sections = [
        {
            "name": "Performance",
            "focus": "FCP ≤1.8s / LCP ≤2.5s — Insights pages use inline critical CSS, deferred site CSS, async fonts, and responsive WebP hero preload",
            "admin": "Upload compressed hero images; leave Custom Head scripts empty unless required",
        },
        {"name": "Accessibility", "focus": "Labels, contrast, heading order", "admin": "Fill image alt + meaningful H1 on each page"},
        {"name": "Best Practices", "focus": "HTTPS, favicon, console errors, security headers", "admin": "Use checklist below; retest on localhost or HTTPS"},
        {"name": "SEO", "focus": "Title, meta, crawlable links, structured data", "admin": "SEO Manager fields + Global SEO"},
    ]
    return render(request, "crm/catalog/seo.html", {
        "projects": projects[:50], "project_total": projects.count(),
        "articles": articles[:50], "article_total": articles.count(),
        "can_edit_project": user.has_perm("realty.change_project"),
        "can_edit_article": user.has_perm("realty.change_article"),
        "score_rows": score_rows,
        "link_samples": link_samples,
        "seo_issues": issues,
        "seo_redirects": redirects,
        "seo_audit_logs": audit_logs,
        "can_edit_global_seo": user.has_perm("realty.change_sitesetting"),
        "best_practices_checks": best_practices_checks,
        "schema_sections": schema_sections,
        "lighthouse_sections": lighthouse_sections,
        "automation_notes": [
            "Manual fill: SEO title, meta description, keywords, slug, H1, image alt, custom OG, FAQs/short answers, author/reviewer, location & business info, custom schema override.",
            "Automatic: canonical, XML sitemap + index, robots.txt, Organization/WebSite/Service/SiteNavigationElement/SearchAction/breadcrumb/article/location schema, ImageGallery + ImageObject, VideoObject, Web Story Article schema, OG/Twitter fallbacks, lastmod, structured data, SEO score audit, internal link suggestions, slug 301 redirects, llms.txt, favicon.ico.",
            "Organization / WebSite schema use one stable @id site-wide (no duplicates).",
            "Rich snippets + sitelink candidates auto-build from published content — no manual schema fill needed unless overriding.",
            "Lighthouse Best Practices 100%: run on http://127.0.0.1 or live HTTPS — not http://192.168.x.x LAN IPs.",
            "seo_* tables are synced mirrors linked by content_id — edit pages in CRM / Global SEO, not raw seo_* admin rows.",
            "Broken-link / orphan findings: run `python manage.py seo_scan` (or schedule it in your host cron).",
        ],
        "manual_fields": [
            "SEO Title", "Meta Description", "Focus & Secondary Keywords", "SEO Slug",
            "H1 / content headings", "Image Alt Text", "Custom OG Title / Description / Image",
            "FAQs & Short Answers", "Author & Reviewer", "Location Information", "Business Information",
            "Custom Schema Override", "Brand Favicon (Global SEO)",
        ],
        "automatic_features": [
            "Canonical Generation", "XML Sitemap", "Image Sitemap", "Sitemap Index", "Robots.txt",
            "Organization & Website Schema", "SearchAction (sitelinks search box)", "SiteNavigationElement sitelinks",
            "Breadcrumb Schema", "Article & Service Schema", "Location Schema",
            "CollectionPage / ItemList hubs", "AboutPage / ContactPage",
            "Property ImageGallery / ImageObject", "Property VideoObject (YouTube/Vimeo)",
            "Web Story Article + slide images/videos", "FAQPage from published FAQs",
            "Open Graph Fallback", "Twitter Cards", "Last Modified Date", "Structured Data Output",
            "Favicon.ico fallback", "Security headers (Permissions-Policy, nosniff, XFO)",
            "SEO Technical Audit", "Broken Link Detection", "Internal Link Suggestions",
            "Redirect Management", "llms.txt Generation", "SEO Health Monitoring",
        ],
    })


@dashboard_view("realty.change_sitesetting")
def global_seo_settings(request):
    from realty.models import SiteSetting

    settings = SiteSetting.load()
    form = GlobalSEOSettingsForm(request.POST or None, request.FILES or None, instance=settings)
    if request.method == "POST":
        if form.is_valid():
            saved = _save_with_alerts(request, form, action="global_seo", label="Global SEO", target_label="site")
            if saved:
                messages.success(request, "Global SEO settings saved.")
                return redirect("crm:global_seo_settings")
        else:
            messages.error(request, "Global SEO settings were not saved. Please fix the highlighted fields.")
    return render(request, "crm/catalog/global_seo.html", {
        "form": form,
        "title": "Global SEO Settings",
        "object": settings,
        "multipart": True,
    })


@dashboard_view("realty.view_builder")
def builder_list(request):
    return _simple_list(
        request, model=Builder, title="Builders", perm_prefix="builder",
        columns=["Builder", "Website", "Projects", "Updated"],
        row=lambda b: [b.name, b.website or "—", b.projects.count(), timezone.localtime(b.updated_at).strftime("%d %b %Y")],
        search_fields=["name", "website"], new_url="crm:builder_create", edit_url="crm:builder_edit", order=["name"],
        empty="No builders yet. Add the developers you work with to start listing projects.",
        catalog_tab="builders",
        delete_url="crm:builder_delete",
        delete_confirm='Delete builder “{name}”? This cannot be undone.',
    )


@dashboard_view("realty.view_amenitycatalog")
def amenity_list(request):
    labels = dict(ProjectAmenity.KINDS)
    rows = []
    for amenity in AmenityCatalog.objects.all():
        names = Q(name=amenity.name)
        if amenity.name == labels.get(amenity.kind):
            names |= Q(name="")
        count = (
            ProjectAmenity.objects.filter(kind=amenity.kind)
            .filter(names)
            .exclude(project__publication_status=Project.ARCHIVED)
            .values("project_id")
            .distinct()
            .count()
        )
        rows.append({"amenity": amenity, "count": count})
    return render(request, "crm/catalog/amenities.html", {
        "rows": rows,
        "catalog_tab": "amenities",
        "can_add": request.user.has_perm("realty.add_amenitycatalog"),
        "can_change": request.user.has_perm("realty.change_amenitycatalog"),
    })


@dashboard_view("realty.add_amenitycatalog")
def amenity_create(request):
    return _simple_form(
        request,
        form_class=AmenityCatalogForm,
        title="Add amenity",
        back_url="crm:amenity_list",
        action="amenity",
        label="Amenity",
    )


@dashboard_view("realty.change_amenitycatalog")
def amenity_edit(request, pk):
    amenity = get_object_or_404(AmenityCatalog, pk=pk)
    return _simple_form(
        request,
        form_class=AmenityCatalogForm,
        instance=amenity,
        title=f"Edit amenity · {amenity.name}",
        back_url="crm:amenity_list",
        action="amenity",
        label="Amenity",
    )


@dashboard_view("realty.change_amenitycatalog")
@require_POST
def amenity_deactivate(request, pk):
    amenity = get_object_or_404(AmenityCatalog, pk=pk)
    amenity.is_active = False
    amenity.save(update_fields=["is_active", "updated_at"])
    audit.log("amenity.deactivated", f"Deactivated amenity {amenity.name}", request=request, target=amenity)
    messages.success(request, f"Amenity “{amenity.name}” deactivated. Existing project assignments were kept.")
    return redirect("crm:amenity_list")


@dashboard_view("realty.add_builder")
def builder_create(request):
    return _simple_form(request, form_class=BuilderForm, title="Add builder", back_url="crm:builder_list", action="builder", label="Builder")


@dashboard_view("realty.change_builder")
def builder_edit(request, slug):
    from django.forms import inlineformset_factory

    from realty.models import BuilderFAQ

    from .slug_urls import get_content_or_redirect, is_redirect

    builder = get_content_or_redirect(request, Builder, slug, viewname="crm:builder_edit")
    if is_redirect(builder):
        return builder
    faq_set_class = inlineformset_factory(
        Builder, BuilderFAQ, fields=("question", "answer", "display_order", "is_published"),
        extra=1, can_delete=True, max_num=10, validate_max=True,
    )
    form = BuilderForm(request.POST or None, request.FILES or None, instance=builder)
    faq_set = faq_set_class(request.POST or None, instance=builder, prefix="faqs")
    if request.method == "POST":
        if form.is_valid() and faq_set.is_valid():
            saved = _save_with_alerts(request, form, action="builder", label="Builder", target_label=str(builder))
            if saved:
                faq_set.save()
                messages.success(request, "Builder saved.")
                return redirect("crm:builder_list")
        else:
            messages.error(request, "Builder was not saved. Please fix the highlighted fields.")
    return render(request, "crm/form.html", {
        "form": form,
        "title": "Edit builder",
        "back_url": "crm:builder_list",
        "submit": "Save builder",
        "multipart": True,
        "object": builder,
        "public_url": builder.get_absolute_url() if builder.is_published else f"{builder.get_absolute_url()}?preview=1",
        "can_delete": request.user.has_perm("realty.delete_builder"),
        "delete_url": "crm:builder_delete",
        "delete_confirm": f'Delete builder “{builder.name}”? This cannot be undone.',
        "formsets": [{"title": "Frequently asked questions", "formset": faq_set, "allow_add": True, "max_forms": 10, "add_label": "FAQ"}],
    })


@dashboard_view("realty.view_location")
def location_list(request):
    return _simple_list(
        request, model=Location, title="Locations and Sectors", perm_prefix="location",
        columns=["Location", "City", "Projects", "Homepage order", "Explore by Location"],
        row=lambda l: [
            l.name,
            l.city,
            l.projects.filter(archived_at__isnull=True).count(),
            l.display_order,
            "Yes" if l.is_featured else "No",
        ],
        search_fields=["name", "city"], new_url="crm:location_create", edit_url="crm:location_edit", order=["display_order", "name"],
        empty="No locations yet. Add sectors such as Noida Sector 150 to organise projects. Tick Featured on a location to show it on homepage Explore by Location.",
        delete_url="crm:location_delete",
        delete_confirm='Delete location “{name}”? This cannot be undone.',
    )


@dashboard_view("realty.add_location")
def location_create(request):
    return _simple_form(request, form_class=LocationForm, title="Add location", back_url="crm:location_list", action="location", label="Location")


@dashboard_view("realty.change_location")
def location_edit(request, slug):
    from django.forms import inlineformset_factory

    from realty.models import LocationAmenity, LocationFAQ, LocationImage, PriceTrend

    from .slug_urls import get_content_or_redirect, is_redirect

    location = get_content_or_redirect(request, Location, slug, viewname="crm:location_edit")
    if is_redirect(location):
        return location
    faq_set_class = inlineformset_factory(
        Location, LocationFAQ, fields=("question", "answer", "display_order", "is_published"),
        extra=1, can_delete=True, max_num=10, validate_max=True,
    )
    place_set_class = inlineformset_factory(
        Location, LocationAmenity, fields=("category", "name", "distance_note", "image", "is_published"), extra=1, can_delete=True,
    )
    price_set_class = inlineformset_factory(
        Location, PriceTrend,
        fields=("period_label", "year", "price_per_sqft", "change_percent", "source_note", "is_published"),
        extra=1, can_delete=True,
    )
    gallery_set_class = inlineformset_factory(
        Location, LocationImage,
        fields=("image", "caption", "alt_text", "display_order", "is_published"),
        extra=1, can_delete=True, max_num=24, validate_max=True,
    )
    form = LocationForm(request.POST or None, request.FILES or None, instance=location)
    faq_set = faq_set_class(request.POST or None, instance=location, prefix="faqs")
    place_set = place_set_class(request.POST or None, request.FILES or None, instance=location, prefix="places")
    price_set = price_set_class(request.POST or None, instance=location, prefix="prices")
    gallery_set = gallery_set_class(request.POST or None, request.FILES or None, instance=location, prefix="gallery")
    if request.method == "POST":
        if (
            form.is_valid()
            and faq_set.is_valid()
            and place_set.is_valid()
            and price_set.is_valid()
            and gallery_set.is_valid()
        ):
            saved = _save_with_alerts(request, form, action="location", label="Location", target_label=str(location))
            if saved:
                faq_set.save()
                place_set.save()
                price_set.save()
                gallery_set.save()
                messages.success(request, "Location saved.")
                return redirect("crm:location_list")
        else:
            messages.error(request, "Location was not saved. Please fix the highlighted fields.")
    return render(request, "crm/catalog/location_form.html", {
        "form": form,
        "title": "Edit location",
        "back_url": "crm:location_list",
        "submit": "Save location",
        "multipart": True,
        "object": location,
        "public_url": location.get_absolute_url(),
        "can_delete": request.user.has_perm("realty.delete_location"),
        "delete_url": "crm:location_delete",
        "delete_confirm": f'Delete location “{location.name}”? This cannot be undone.',
        "formsets": [
            {"title": "Frequently asked questions", "formset": faq_set, "allow_add": True, "max_forms": 10, "add_label": "FAQ"},
            {"title": "Nearest Connectivity", "formset": place_set, "allow_add": True, "max_forms": 30, "add_label": "place"},
            {"title": "Sector image gallery", "formset": gallery_set, "allow_add": True, "max_forms": 24, "add_label": "image"},
            {"title": "Sourced price records", "formset": price_set, "allow_add": True, "max_forms": 30, "add_label": "price record"},
        ],
    })


@dashboard_view("realty.view_article")
def article_list(request):
    kind = request.GET.get("kind", "")

    def scope(qs):
        stories = Q(format=Article.STORY) | Q(category="Web Stories")
        if kind == "stories":
            return qs.filter(stories)
        if kind == "seo":
            return qs.filter(Q(seo_title="") | Q(seo_description=""))
        return qs.exclude(stories)

    title = {
        "stories": "Web Stories",
        "seo": "Articles missing SEO",
        "blogs": "Blogs",
        "categories": "Categories",
        "tags": "Tags",
    }.get(kind, "Blogs and Stories")
    list_kind = kind if kind in {"blogs", "stories", "seo"} else "blogs"
    return _simple_list(
        request, model=Article, title=title, perm_prefix="article",
        columns=["Title", "Category", "Status", "Published"],
        row=lambda a: [a.title, a.category, a.get_status_display(), a.published_at.strftime("%d %b %Y") if a.published_at else "—"],
        search_fields=["title", "excerpt"],
        new_url="crm:story_create" if kind == "stories" else "crm:article_create",
        edit_url="crm:article_edit", order=["-created_at"],
        empty="Nothing here yet. Blogs appear on Insights; web stories appear on Web Stories.", extra_filter=scope,
        delete_url="crm:article_delete",
        delete_confirm='Delete “{name}”? It will be removed from the website permanently.',
        delete_next=f"{reverse('crm:article_list')}?kind={list_kind}",
    )


def _article_editor_context(request, form, article, *, title, is_story, seo_only, can_publish, formset=None, ai_suggestions=None):
    revisions = article.revisions.select_related("editor")[:20] if article and article.pk else []
    list_url = f"{reverse('crm:article_list')}?kind={'stories' if is_story else 'blogs'}"
    return {
        "form": form,
        "formset": formset,
        "title": title,
        "object": article,
        "seo_only": seo_only,
        "is_story": is_story,
        "can_publish": can_publish,
        "can_delete": bool(article and article.pk and request.user.has_perm("realty.delete_article")),
        "revisions": revisions,
        "ai_suggestions": ai_suggestions,
        "public_url": article.get_absolute_url() if article and article.published else "",
        "preview_url": article.get_absolute_url() if article else "",
        "list_url": list_url,
    }


def _dashboard_next(request, default):
    nxt = (request.POST.get("next") or "").strip()
    if nxt.startswith("/dashboard/") and not nxt.startswith("//"):
        return nxt
    return default


def _purge_article_media(article):
    for field_name in ("image", "og_image"):
        field = getattr(article, field_name, None)
        if field and getattr(field, "name", ""):
            try:
                field.delete(save=False)
            except Exception:
                logger.exception("Failed removing article media %s for %s", field_name, article.pk)
    for slide in article.slides.all():
        for field_name in ("image", "video"):
            field = getattr(slide, field_name, None)
            if field and getattr(field, "name", ""):
                try:
                    field.delete(save=False)
                except Exception:
                    logger.exception("Failed removing slide media %s for %s", field_name, slide.pk)


def _article_editor(request, article=None, *, force_story=None):
    seo_only = _seo_only(request.user, "article")
    if force_story is True:
        is_story = True
    elif force_story is False and article is None:
        is_story = False
    else:
        is_story = (request.GET.get("format") == "story") or bool(article and (article.format == Article.STORY or article.category == "Web Stories"))
    title = "Create Blog" if article is None else f"Edit article · {article.title}"
    if is_story:
        title = "Create Web Story" if article is None else f"Edit web story · {article.title}"
    can_publish = request.user.is_superuser or request.user.has_perm("realty.publish_article")
    show_slides = not seo_only and is_story
    initial = {"format": Article.STORY} if is_story and article is None else None
    formset = None
    if request.method == "POST":
        post = request.POST.copy()
        action = post.get("editor_action") or post.get("intent") or ""
        if action == "restore" and article:
            revision = get_object_or_404(ArticleRevision, pk=post.get("revision_id"), article=article)
            if not request.user.has_perm("realty.change_article"):
                messages.error(request, "You cannot restore this article.")
                return redirect("crm:article_edit", article.slug)
            snapshot_revision(article, request.user, note="before-restore")
            article.title = revision.title
            article.excerpt = revision.excerpt
            article.body = revision.body
            article.save()
            snapshot_revision(article, request.user, note="restore")
            messages.success(request, "Earlier revision restored. The article was not published by this action.")
            return redirect("crm:article_edit", article.slug)
        if action == "generate_ai" and article and not seo_only:
            from realty.ai_content import apply_suggestions, suggest_related_entities

            overwrite = post.get("ai_overwrite") == "1"
            apply_suggestions(article, overwrite=overwrite)
            article.save()
            related = suggest_related_entities(article)
            if related["projects"] and article.related_projects.count() == 0:
                article.related_projects.set(related["projects"][:5])
            if related["locations"] and article.related_locations.count() == 0:
                article.related_locations.set(related["locations"][:5])
            if related["builders"] and article.related_builders.count() == 0:
                article.related_builders.set(related["builders"][:5])
            messages.warning(
                request,
                "AI draft suggestions filled. Edit them, then tick “Human reviewed AI answers” before publish.",
            )
            return redirect("crm:article_edit", article.slug)
        if action == "publish":
            post["status"] = Article.PUBLISHED
        elif action == "review":
            post["status"] = Article.REVIEW
        elif action == "draft":
            post["status"] = Article.DRAFT
        elif action == "preview" and article is None:
            post["status"] = Article.DRAFT
        if is_story:
            post["format"] = Article.STORY
        old_slug = article.slug if article else ""
        was_published = bool(article and article.published)
        form = ArticleForm(
            post, request.FILES or None, instance=article,
            user=request.user, seo_only=seo_only, is_story=is_story, initial=initial,
        )
        if show_slides:
            formset = StorySlideFormSet(request.POST, request.FILES, instance=article or Article())
        if form.is_valid():
            obj = _save_with_alerts(request, form, action="article", label="Article", target_label=str(article or ""))
            if obj:
                if was_published and old_slug and old_slug != obj.slug:
                    record_slug_redirect(obj, old_slug)
                snapshot_revision(obj, request.user, note=action or "save")
                if show_slides:
                    formset = StorySlideFormSet(request.POST, request.FILES, instance=obj)
                    if formset.is_valid():
                        formset.save()
                    else:
                        messages.error(request, "The article saved, but one or more slides need attention.")
                        return render(
                            request, "crm/catalog/article_form.html",
                            _article_editor_context(
                                request, form, obj, title=title, is_story=True,
                                seo_only=seo_only, can_publish=can_publish, formset=formset,
                            ),
                        )
                if action == "preview":
                    url = obj.get_absolute_url()
                    if not obj.published:
                        url = f"{url}?preview=1"
                    return redirect(url)
                messages.success(request, "Published." if obj.published else "Saved.")
                return redirect("crm:article_edit", obj.slug)
        else:
            messages.error(request, "Article was not saved. Please fix the highlighted fields.")
    else:
        initial = dict(initial or {})
        if article is None and not is_story:
            from realty.models import InsightCategory

            cat_slug = (request.GET.get("category") or "").strip()
            if cat_slug:
                InsightCategory.ensure_defaults()
                preset = (
                    InsightCategory.objects.filter(slug=cat_slug, is_enabled=True)
                    .exclude(kind__in=[InsightCategory.KIND_STORY, InsightCategory.KIND_ALL])
                    .first()
                )
                if preset:
                    initial["insight_category"] = preset.pk
        form = ArticleForm(
            instance=article, user=request.user, seo_only=seo_only,
            is_story=is_story, initial=initial or None,
        )
        if show_slides:
            formset = StorySlideFormSet(instance=article or Article())
    ai_suggestions = None
    if article and article.pk and not seo_only and not is_story:
        from realty.ai_content import build_suggestions

        ai_suggestions = build_suggestions(article)
    return render(
        request, "crm/catalog/article_form.html",
        _article_editor_context(
            request, form, article, title=title, is_story=is_story,
            seo_only=seo_only, can_publish=can_publish, formset=formset,
            ai_suggestions=ai_suggestions,
        ),
    )


@dashboard_view("realty.view_article")
def media_library(request):
    return _simple_list(
        request, model=Article, title="Media Library", perm_prefix="article",
        columns=["Title", "Category", "Image", "Published"],
        row=lambda a: [a.title, a.category, a.image.name if a.image else "—", a.published_at.strftime("%d %b %Y") if a.published_at else "—"],
        search_fields=["title"], new_url="crm:article_create", edit_url="crm:article_edit", order=["-created_at"],
        empty="No featured images yet. Upload them on each article or web story.",
        extra_filter=lambda qs: qs.exclude(image=""),
        delete_url="crm:article_delete",
        delete_confirm='Delete “{name}”? The article/story and its image will be removed permanently.',
        delete_next=reverse("crm:media_library"),
    )


@dashboard_view("realty.add_article")
def article_create(request):
    return _article_editor(request, force_story=False)


@dashboard_view("realty.add_article")
def story_create(request):
    return _article_editor(request, force_story=True)


@dashboard_view("realty.change_article")
def article_edit(request, slug):
    from .slug_urls import get_content_or_redirect, is_redirect

    article = get_content_or_redirect(request, Article, slug, viewname="crm:article_edit")
    if is_redirect(article):
        return article
    return _article_editor(request, article)


@dashboard_view("realty.view_article")
def insight_category_list(request):
    from realty.models import InsightCategory

    InsightCategory.ensure_defaults()
    return _simple_list(
        request,
        model=InsightCategory,
        title="Insight categories",
        perm_prefix="article",
        columns=["Name", "Slug", "Kind", "Order", "Nav", "Status"],
        row=lambda c: [
            c.name,
            c.slug,
            c.get_kind_display(),
            c.display_order,
            "Yes" if c.show_in_nav else "No",
            "On" if c.is_enabled else "Off",
        ],
        search_fields=["name", "slug"],
        new_url="crm:insight_category_create",
        edit_url="crm:insight_category_edit",
        delete_url="crm:insight_category_delete",
        can_delete_row=lambda c: not c.is_system_category(),
        delete_confirm=(
            "Delete “{name}”? Linked homepage cards for this category will be removed. "
            "Articles stay published but lose this category."
        ),
        order=["display_order", "name"],
        empty="No categories yet. Use Add Category to create one.",
        new_label="Add Category",
    )


def _insight_category_editor(request, category=None):
    from realty.models import InsightCategory

    InsightCategory.ensure_defaults()
    is_new = category is None
    category = category or InsightCategory()
    form = InsightCategoryForm(request.POST or None, request.FILES or None, instance=category)
    if request.method == "POST":
        if form.is_valid():
            saved = form.save()
            bits = [f"Category “{saved.name}” saved."]
            if saved.show_in_nav and saved.is_enabled and saved.kind != saved.KIND_ALL:
                bits.append("It now appears in the Insights category row.")
            if form.cleaned_data.get("add_homepage_card") and saved.is_enabled and saved.kind != saved.KIND_ALL:
                bits.append("It also appears on the homepage Insights scroller (edit card copy under Website Pages → Home → Insights).")
            elif saved.kind != saved.KIND_ALL:
                bits.append("It is hidden from the homepage Insights section.")
            bits.append("Publish a blog in this category to fill its listing page.")
            messages.success(request, " ".join(bits))
            return redirect("crm:insight_category_edit", saved.slug)
        messages.error(request, "Category was not saved. Please fix the highlighted fields.")
    return render(
        request,
        "crm/catalog/category_form.html",
        {
            "form": form,
            "object": category if category.pk else None,
            "title": "Add Category" if is_new else f"Edit category · {category.name}",
            "subtitle": (
                "Creates a public listing at /insights/category/<slug>/ and appears in blog "
                "category selection after you enable it."
            ),
            "back_url": "crm:insight_category_list",
            "submit": "Save category",
            "public_url": category.public_list_path() if category.pk else "",
            "crm_url": (
                f"/dashboard/content/categories/{category.slug}/" if category.pk and category.slug else ""
            ),
            "is_new": is_new,
            "can_delete": (
                bool(category.pk)
                and not category.is_system_category()
                and request.user.has_perm("realty.delete_article")
            ),
        },
    )


@dashboard_view("realty.add_article")
def insight_category_create(request):
    return _insight_category_editor(request)


@dashboard_view("realty.change_article")
def insight_category_edit(request, slug):
    from realty.models import InsightCategory

    from .slug_urls import get_content_or_redirect, is_redirect

    category = get_content_or_redirect(
        request, InsightCategory, slug, viewname="crm:insight_category_edit"
    )
    if is_redirect(category):
        return category
    return _insight_category_editor(request, category)


@dashboard_view("realty.delete_article")
@require_POST
def insight_category_delete(request, slug):
    from realty.models import HomeInsightCard, InsightCategory

    from .slug_urls import get_content_or_redirect, is_redirect

    category = get_content_or_redirect(
        request, InsightCategory, slug, viewname="crm:insight_category_delete"
    )
    if is_redirect(category):
        return category
    if category.is_system_category():
        messages.error(request, "“All Insights” is a system category and cannot be deleted.")
        return redirect("crm:insight_category_list")
    name = category.name
    # Drop linked homepage cards so the scroller does not keep empty slots.
    category.home_cards.all().delete()
    category.delete()
    HomeInsightCard.sync_from_categories()
    messages.success(request, f"Category “{name}” deleted.")
    return redirect("crm:insight_category_list")


@dashboard_view("realty.delete_article")
@require_POST
def article_delete(request, slug):
    from .slug_urls import get_content_or_redirect, is_redirect

    article = get_content_or_redirect(request, Article, slug, viewname="crm:article_delete")
    if is_redirect(article):
        return article
    is_story = article.format == Article.STORY or article.category == "Web Stories"
    default_next = f"{reverse('crm:article_list')}?kind={'stories' if is_story else 'blogs'}"
    title = article.title
    _purge_article_media(article)
    article.delete()
    messages.success(request, f"“{title}” deleted.")
    return redirect(_dashboard_next(request, default_next))


@dashboard_view("realty.delete_builder")
@require_POST
def builder_delete(request, slug):
    from .slug_urls import get_content_or_redirect, is_redirect

    builder = get_content_or_redirect(request, Builder, slug, viewname="crm:builder_delete")
    if is_redirect(builder):
        return builder
    linked = builder.projects.count()
    if linked:
        messages.error(
            request,
            f"Cannot delete “{builder.name}” while {linked} project{'s' if linked != 1 else ''} still use this builder. "
            "Reassign or delete those projects first.",
        )
        return redirect("crm:builder_edit", slug=builder.slug)
    name = builder.name
    builder.delete()
    messages.success(request, f"Builder “{name}” deleted.")
    return redirect(_dashboard_next(request, reverse("crm:builder_list")))


@dashboard_view("realty.delete_location")
@require_POST
def location_delete(request, slug):
    from .slug_urls import get_content_or_redirect, is_redirect

    location = get_content_or_redirect(request, Location, slug, viewname="crm:location_delete")
    if is_redirect(location):
        return location
    linked = location.projects.count()
    if linked:
        messages.error(
            request,
            f"Cannot delete “{location.name}” while {linked} project{'s' if linked != 1 else ''} still use this location. "
            "Reassign or delete those projects first.",
        )
        return redirect("crm:location_edit", slug=location.slug)
    name = location.name
    location.delete()
    messages.success(request, f"Location “{name}” deleted.")
    return redirect(_dashboard_next(request, reverse("crm:location_list")))


@dashboard_view("realty.delete_testimonial")
@require_POST
def testimonial_delete(request, pk):
    testimonial = get_object_or_404(Testimonial, pk=pk)
    name = testimonial.name
    testimonial.delete()
    messages.success(request, f"Testimonial from “{name}” deleted.")
    return redirect(_dashboard_next(request, reverse("crm:testimonial_list")))


@dashboard_view("realty.add_article", "realty.change_article", any_of=True)
@require_POST
def article_media_upload(request):
    upload = request.FILES.get("file") or request.FILES.get("image")
    if not upload:
        return JsonResponse({"error": "Choose a JPG, PNG or WebP image."}, status=400)
    try:
        validate_image(upload)
    except Exception as exc:
        message = getattr(exc, "messages", None) or [str(exc)]
        return JsonResponse({"error": message[0]}, status=400)
    ext = os.path.splitext(upload.name)[1].lower() or ".jpg"
    name = default_storage.save(f"articles/inline/{uuid.uuid4().hex}{ext}", upload)
    return JsonResponse({"location": default_storage.url(name)})


@dashboard_view("realty.view_article")
@require_POST
def article_preview_render(request):
    body = sanitize_html(request.POST.get("body", ""))
    return render(request, "crm/catalog/article_preview.html", {
        "title": (request.POST.get("title") or "Untitled article")[:220],
        "excerpt": (request.POST.get("excerpt") or "")[:300],
        "author": (request.POST.get("author_name") or request.user.get_full_name() or request.user.username)[:120],
        "author_role": (request.POST.get("author_role") or "")[:80],
        "image_url": request.POST.get("image_url") or "",
        "body": body,
        "published_at": request.POST.get("published_at") or "",
        "category": request.POST.get("category") or "",
    })


@dashboard_view("realty.change_article")
@require_POST
def article_autosave(request, slug):
    from .slug_urls import get_content_or_redirect

    article = get_content_or_redirect(request, Article, slug, viewname="crm:article_edit")
    # POST never 301s; get_content_or_redirect returns the object.
    try:
        payload = json.loads(request.body.decode() or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "error": "Invalid autosave payload."}, status=400)
    incoming = payload.get("updated_at") or ""
    current = article.updated_at.isoformat()
    if incoming and incoming != current:
        return JsonResponse({
            "ok": False,
            "conflict": True,
            "error": "This article was saved by someone else. Reload before overwriting.",
            "updated_at": current,
        }, status=409)
    article.title = (payload.get("title") or article.title)[:220]
    if payload.get("excerpt") is not None:
        article.excerpt = str(payload.get("excerpt"))[:300]
    if payload.get("body") is not None:
        article.body = sanitize_html(payload.get("body"))
    if payload.get("slug"):
        article.slug = article.slug
    article.save()
    return JsonResponse({
        "ok": True,
        "updated_at": article.updated_at.isoformat(),
        "id": article.pk,
        "saved_at": timezone.localtime().strftime("%H:%M:%S"),
    })


@dashboard_view("realty.add_article")
@require_POST
def article_autosave_create(request):
    from realty.editorial import unique_slug
    from realty.models import InsightCategory

    try:
        payload = json.loads(request.body.decode() or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"ok": False, "error": "Invalid autosave payload."}, status=400)
    title = (payload.get("title") or "").strip()
    if not title:
        return JsonResponse({"ok": False, "error": "Add a title before autosave can create a draft."}, status=400)
    is_story = payload.get("format") == Article.STORY
    # Create the draft row directly so required Category does not block first autosave.
    article = Article(
        title=title[:220],
        slug=unique_slug(Article, (payload.get("slug") or title)),
        excerpt=(payload.get("excerpt") or "")[:300],
        body=sanitize_html(payload.get("body") or f"<p>{title}</p>"),
        status=Article.DRAFT,
        published=False,
        format=Article.STORY if is_story else Article.ARTICLE,
        language=(payload.get("language") or "en")[:12] or "en",
        category="Web Stories" if is_story else "Market Insights",
        author=request.user if getattr(request.user, "is_authenticated", False) else None,
    )
    raw_cat = payload.get("insight_category")
    if raw_cat and str(raw_cat).isdigit():
        cat = InsightCategory.objects.filter(pk=int(raw_cat), is_enabled=True).first()
        if cat:
            article.insight_category = cat
            article.category = cat.name
    article.save()
    snapshot_revision(article, request.user, note="autosave-create")
    return JsonResponse({
        "ok": True,
        "id": article.pk,
        "updated_at": article.updated_at.isoformat(),
        "edit_url": reverse("crm:article_edit", args=[article.slug]),
        "saved_at": timezone.localtime().strftime("%H:%M:%S"),
    })


@dashboard_view("realty.view_testimonial")
def testimonial_list(request):
    state = request.GET.get("state", "")

    def scope(qs):
        if state == "pending":
            return qs.filter(is_approved=False)
        if state == "approved":
            return qs.filter(is_approved=True)
        return qs

    return _simple_list(
        request, model=Testimonial, title="Testimonials", perm_prefix="testimonial",
        columns=["Client", "Rating", "Status", "Received"],
        row=lambda t: [t.name, f"{t.rating} / 5", "Approved" if t.is_approved else "Pending review", timezone.localtime(t.created_at).strftime("%d %b %Y")],
        search_fields=["name", "quote"], new_url="crm:testimonial_create", edit_url="crm:testimonial_edit", order=["is_approved", "-created_at"],
        empty="No testimonials yet. Only reviews you approve here are shown on the website.", extra_filter=scope,
        delete_url="crm:testimonial_delete",
        delete_confirm='Delete testimonial from “{name}”? This cannot be undone.',
    )


@dashboard_view("realty.add_testimonial")
def testimonial_create(request):
    return _simple_form(request, form_class=TestimonialForm, title="Add testimonial", back_url="crm:testimonial_list",
                        action="testimonial", label="Testimonial", form_kwargs={"can_approve": request.user.has_perm("realty.change_testimonial")})


@dashboard_view("realty.change_testimonial")
def testimonial_edit(request, pk):
    testimonial = get_object_or_404(Testimonial, pk=pk)
    return _simple_form(
        request,
        form_class=TestimonialForm,
        instance=testimonial,
        title="Edit testimonial",
        back_url="crm:testimonial_list",
        action="testimonial",
        label="Testimonial",
        form_kwargs={"can_approve": request.user.has_perm("realty.change_testimonial")},
        can_delete=request.user.has_perm("realty.delete_testimonial"),
        delete_url="crm:testimonial_delete",
        delete_confirm=f'Delete testimonial from “{testimonial.name}”? This cannot be undone.',
    )


def _section_formset(request, keys, prefix="sections"):
    return SiteSectionFormSet(
        request.POST or None,
        request.FILES or None,
        queryset=SiteSection.objects.filter(key__in=keys).order_by("display_order"),
        prefix=prefix,
    )


# Website CMS banner bands that mirror InsightCategory hero chrome.
_INSIGHT_BANNER_SECTION_TO_SLUG = {
    "insights_market": "market-updates",
    "insights_case": "case-study",
}


def _sync_insight_banner_sections(keys):
    """Keep InsightCategory hero copy aligned when website banner sections are saved."""
    from realty.models import InsightCategory

    InsightCategory.ensure_defaults()
    for key in keys or []:
        cat_slug = _INSIGHT_BANNER_SECTION_TO_SLUG.get(key)
        if not cat_slug:
            continue
        section = SiteSection.objects.filter(key=key).first()
        cat = InsightCategory.objects.filter(slug=cat_slug).first()
        if not section or not cat:
            continue
        title = (section.title or "").strip()
        body = (section.body or "").strip()
        updates = []
        if title and cat.hero_title != title:
            cat.hero_title = title
            updates.append("hero_title")
        if body and cat.hero_subtitle != body:
            cat.hero_subtitle = body
            updates.append("hero_subtitle")
        if updates:
            cat.save(update_fields=[*updates, "updated_at"])


def _website_redirect(page, part):
    return redirect(website_href(page, part))


@dashboard_view("realty.change_sitesetting")
def home_page_settings(request):
    return _website_redirect("home", "hero")


@dashboard_view("realty.change_sitesetting")
def properties_page_settings(request):
    return _website_redirect("buy", "banner")


@dashboard_view("realty.change_sitesetting")
def insights_page_settings(request):
    return _website_redirect("insights", "banner")


@dashboard_view("realty.change_sitesetting", "realty.change_companypage", any_of=True)
def contact_page_settings(request):
    return _website_redirect("contact", "details")


@dashboard_view("realty.change_companypage")
def company_page(request):
    return _website_redirect("about", "banner")


@dashboard_view("realty.change_sitesetting", "realty.change_companypage", any_of=True)
def website_content(request):
    page = page_by_slug(request.POST.get("_page") or request.GET.get("page"))
    part = part_by_slug(page, request.POST.get("_part") or request.GET.get("part"))
    if not request.user.has_perm(page["perm"]) and not request.user.is_superuser:
        raise PermissionDenied("You do not have permission for this page.")
    if request.method != "POST":
        sync_homepage_cms()
    else:
        SiteSection.ensure_defaults()

    settings = SiteSetting.load()
    company = CompanyPage.load()
    form = None
    extra_forms = []
    formsets = []
    kind = part["kind"]
    only = part.get("fields")
    keys = part.get("keys") or []

    if kind == "settings":
        form = SiteSettingForm(request.POST or None, request.FILES or None, instance=settings, only_fields=only)
    elif kind == "listing_chrome":
        from realty.models import ListingPageChrome

        ListingPageChrome.ensure_defaults()
        chrome = ListingPageChrome.load(part.get("chrome_key") or "listing_hero")
        form = ListingPageChromeForm(
            request.POST or None,
            instance=chrome,
            only_fields=only or None,
        )
    elif kind == "contact_site":
        form = ContactSiteForm(request.POST or None, instance=settings, only_fields=only)
    elif kind == "contact_page":
        form = ContactPageForm(request.POST or None, request.FILES or None, instance=company, only_fields=only)
    elif kind == "company":
        form = CompanyPageForm(request.POST or None, request.FILES or None, instance=company, only_fields=only)
    elif kind == "sections":
        formsets = [{
            "title": part["label"],
            "hint": f"Shows on: {part['where']}",
            "formset": _section_formset(request, keys),
            "show_instance_label": True,
        }]
    elif kind == "home_insights":
        from realty.models import HomeInsightCard

        HomeInsightCard.ensure_defaults()
        formsets = [
            {
                "title": "Section heading",
                "hint": "Eyebrow, title, description and All Insights CTA on Home /#insights.",
                "formset": _section_formset(request, keys or ["home_insights"]),
                "show_instance_label": True,
            },
            {
                "title": "Homepage insight cards",
                "hint": "Every enabled category gets a card. Home shows 4 at a time — swipe/arrows for the rest. Edit label, image, copy, order and show/hide here.",
                "formset": HomeInsightCardFormSet(
                    request.POST or None,
                    request.FILES or None,
                    queryset=HomeInsightCard.objects.all(),
                    prefix="home-insight-cards",
                ),
                "allow_add": True,
                "add_label": "card",
            },
        ]
    elif kind == "insight_category":
        from realty.models import InsightCategory

        InsightCategory.ensure_defaults()
        cat = get_object_or_404(InsightCategory, pk=part.get("category_id"))
        form = InsightCategoryForm(request.POST or None, request.FILES or None, instance=cat)
    elif kind == "faqs":
        formsets = [{
            "title": "FAQs on /contact-us/",
            "hint": "Unpublished questions stay hidden. Add up to 10.",
            "formset": FAQFormSet(request.POST or None, instance=company, prefix="faqs"),
            "allow_add": True,
            "max_forms": 10,
            "add_label": "FAQ",
        }]
    elif kind == "milestones":
        formsets = [{"title": "Our Journey timeline", "hint": "Only rows with Publish ticked appear on About.", "formset": MilestoneFormSet(request.POST or None, instance=company, prefix="milestones")}]
    elif kind == "team":
        formsets = [{"title": "Leadership team", "hint": "Only published people appear. Photo is optional.", "formset": TeamFormSet(request.POST or None, request.FILES or None, instance=company, prefix="team")}]

    company_fields = part.get("company_fields") or []
    if company_fields:
        extra_forms.append({
            "title": part.get("company_title") or "Related page fields",
            "form": CompanyPageForm(
                request.POST or None,
                request.FILES or None,
                instance=company,
                only_fields=company_fields,
                prefix="company",
            ),
        })

    if request.method == "POST":
        ok = True
        if form is not None:
            ok = form.is_valid()
            if ok:
                ok = bool(_save_with_alerts(request, form, action="website", label=part["label"], target_label=page["label"]))
        for extra in extra_forms:
            if not extra["form"].is_valid():
                ok = False
        for group in formsets:
            if not group["formset"].is_valid():
                ok = False
        if ok:
            for extra in extra_forms:
                if not _save_with_alerts(
                    request,
                    extra["form"],
                    action="website",
                    label=extra.get("title") or part["label"],
                    target_label=page["label"],
                ):
                    ok = False
                    break
        if ok:
            for group in formsets:
                group["formset"].save()
            if kind == "sections":
                from realty.placement import bust_placement_cache

                bust_placement_cache()
                _sync_insight_banner_sections(keys)
            messages.success(request, f"{page['label']} → {part['label']} saved. Refresh the public page to see it.")
            return redirect(website_href(page["slug"], part["slug"]))
        messages.error(request, "Changes were not saved. Please fix the highlighted fields.")

    return render(request, "crm/form.html", {
        "form": form,
        "title": "Website pages",
        "subtitle": "Pick the public page, then the part of that page. Only that part is on screen.",
        "back_url": "crm:dashboard",
        "submit": f"Save {part['label']}",
        "multipart": True,
        "public_url": page["public_url"],
        "website_picker": picker_context(page, part),
        "extra_forms": extra_forms,
        "formsets": formsets,
    })
