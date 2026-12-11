"""SEO registry helpers: content_id linking, sync, slug redirects, audit."""

from __future__ import annotations

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.urls import NoReverseMatch

from .models import (
    SEOAuditLog,
    SEOContent,
    SEOGlobalSettings,
    SEOInternalLink,
    SEOLocation,
    SEOMeta,
    SEORedirect,
    SEOSchema,
    SEOSocialMeta,
)


def _absolute_path(obj) -> str:
    getter = getattr(obj, "get_absolute_url", None)
    if not callable(getter):
        return ""
    try:
        return getter() or ""
    except (NoReverseMatch, Exception):
        return ""


def _slug_of(obj) -> str:
    return (getattr(obj, "slug", None) or "").strip()


def _title_of(obj) -> str:
    for attr in ("name", "title", "resolved_seo_title"):
        value = getattr(obj, attr, None)
        if callable(value):
            try:
                value = value()
            except Exception:
                value = ""
        if value:
            return str(value)[:220]
    return str(obj)[:220]


@transaction.atomic
def ensure_content(obj, *, auto_redirect_on_slug_change=None, actor=None) -> SEOContent:
    """Get/create SEOContent for a model instance and keep path/slug in sync."""
    ct = ContentType.objects.get_for_model(obj, for_concrete_model=False)
    content, created = SEOContent.objects.get_or_create(
        content_type=ct,
        object_id=obj.pk,
        defaults={
            "path": _absolute_path(obj),
            "slug": _slug_of(obj),
            "title": _title_of(obj),
            "auto_redirect_on_slug_change": True if auto_redirect_on_slug_change is None else bool(auto_redirect_on_slug_change),
        },
    )
    old_path = (content.path or "").strip()
    new_path = (_absolute_path(obj) or "").strip()
    new_slug = _slug_of(obj)
    new_title = _title_of(obj)
    changed = False

    if auto_redirect_on_slug_change is not None and content.auto_redirect_on_slug_change != bool(auto_redirect_on_slug_change):
        content.auto_redirect_on_slug_change = bool(auto_redirect_on_slug_change)
        changed = True

    if new_path and old_path and new_path != old_path and content.auto_redirect_on_slug_change:
        create_slug_redirect(old_path, new_path, content=content, actor=actor)

    if new_path and new_path != content.path:
        content.path = new_path
        changed = True
    if new_slug != content.slug:
        content.slug = new_slug
        changed = True
    if new_title and new_title != content.title:
        content.title = new_title
        changed = True
    if changed or created:
        content.save()
        log_audit(
            content,
            actor=actor,
            action="create" if created else "sync",
            note=f"Synced {ct.app_label}.{ct.model}:{obj.pk}",
        )
    SEOMeta.objects.get_or_create(content=content)
    SEOSchema.objects.get_or_create(content=content)
    SEOSocialMeta.objects.get_or_create(content=content)
    return content


def create_slug_redirect(from_path: str, to_url: str, *, content=None, actor=None, permanent=True) -> SEORedirect | None:
    from_path = (from_path or "").strip()
    to_url = (to_url or "").strip()
    if not from_path.startswith("/"):
        return None
    if from_path.startswith(("/dashboard", "/admin", "/static", "/media")):
        return None
    from_path = from_path.rstrip("/") or "/"
    to_url = to_url or "/"
    if from_path == (to_url.rstrip("/") or "/"):
        return None
    redirect, created = SEORedirect.objects.update_or_create(
        from_path=from_path,
        defaults={
            "to_url": to_url,
            "is_permanent": permanent,
            "is_active": True,
            "auto_created": True,
            "content": content,
            "note": "Auto-created from slug/path change",
        },
    )
    log_audit(
        content,
        actor=actor,
        action="redirect_auto" if created else "redirect_update",
        field_name="from_path",
        old_value=from_path,
        new_value=to_url,
        note="Slug change redirect",
    )
    return redirect


def log_audit(content, *, actor=None, action="update", field_name="", old_value="", new_value="", note=""):
    return SEOAuditLog.objects.create(
        content=content,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=(action or "update")[:60],
        field_name=(field_name or "")[:80],
        old_value=str(old_value or "")[:5000],
        new_value=str(new_value or "")[:5000],
        note=(note or "")[:240],
    )


def sync_meta_from_project(project, *, actor=None) -> SEOContent:
    content = ensure_content(project, actor=actor)
    meta, _ = SEOMeta.objects.get_or_create(content=content)
    meta.seo_title = project.seo_title or ""
    meta.meta_description = project.seo_description or ""
    meta.focus_keyword = getattr(project, "focus_keyword", "") or ""
    meta.secondary_keywords = getattr(project, "secondary_keywords", "") or ""
    meta.canonical_url = getattr(project, "canonical_url", "") or ""
    meta.robots_index = getattr(project, "robots_index", "") or ""
    meta.robots_follow = getattr(project, "robots_follow", "") or ""
    meta.h1 = getattr(project, "seo_h1", "") or ""
    meta.breadcrumb_title = getattr(project, "breadcrumb_title", "") or ""
    meta.breadcrumb_parent = getattr(project, "breadcrumb_parent", "") or ""
    meta.last_modified = getattr(project, "seo_last_modified", None) or project.updated_at
    meta.save()

    schema, _ = SEOSchema.objects.get_or_create(content=content)
    schema.schema_type = getattr(project, "schema_type", "") or ""
    schema.custom_schema_json = getattr(project, "custom_schema_json", "") or ""
    schema.schema_auto = not bool((project.schema_type or "").strip())
    schema.save()

    social, _ = SEOSocialMeta.objects.get_or_create(content=content)
    social.og_title = getattr(project, "og_title", "") or ""
    social.og_description = getattr(project, "og_description", "") or ""
    social.twitter_card = getattr(project, "twitter_card", "") or "summary_large_image"
    if getattr(project, "og_image", None):
        try:
            social.og_image_url = project.og_image.url
        except ValueError:
            pass
    social.save()
    return content


def sync_meta_from_article(article, *, actor=None) -> SEOContent:
    content = ensure_content(article, actor=actor)
    meta, _ = SEOMeta.objects.get_or_create(content=content)
    meta.seo_title = article.seo_title or ""
    meta.meta_description = article.seo_description or ""
    meta.focus_keyword = getattr(article, "focus_keyword", "") or ""
    meta.secondary_keywords = getattr(article, "secondary_keywords", "") or ""
    meta.h1 = getattr(article, "seo_h1", "") or ""
    meta.canonical_url = article.canonical_url or ""
    meta.robots_index = "index" if article.robots_index else "noindex"
    meta.last_modified = article.updated_at
    meta.save()

    social, _ = SEOSocialMeta.objects.get_or_create(content=content)
    if article.og_image:
        try:
            social.og_image_url = article.og_image.url
        except ValueError:
            pass
    social.og_title = getattr(article, "og_title", "") or article.seo_title or article.title
    social.og_description = getattr(article, "og_description", "") or article.seo_description or article.excerpt
    social.save()

    SEOSchema.objects.get_or_create(content=content)
    return content


def sync_meta_from_location(location, *, actor=None) -> SEOContent:
    content = ensure_content(location, actor=actor)
    meta, _ = SEOMeta.objects.get_or_create(content=content)
    meta.seo_title = location.seo_title or ""
    meta.meta_description = location.seo_description or ""
    meta.last_modified = location.updated_at
    meta.save()

    loc, _ = SEOLocation.objects.get_or_create(content=content)
    loc.location_name = location.name
    loc.country = getattr(location, "country", "") or "India"
    loc.state = getattr(location, "state", "") or ""
    loc.city = location.city or ""
    loc.area = getattr(location, "area", "") or ""
    loc.address = getattr(location, "address", "") or ""
    loc.postal_code = getattr(location, "postal_code", "") or ""
    loc.latitude = location.latitude
    loc.longitude = location.longitude
    loc.business_phone = getattr(location, "business_phone", "") or ""
    loc.google_maps_url = getattr(location, "google_maps_url", "") or ""
    loc.google_business_url = getattr(location, "google_business_url", "") or ""
    loc.opening_hours = getattr(location, "opening_hours", "") or ""
    loc.location_description = getattr(location, "about", "") or ""
    loc.save()

    schema, _ = SEOSchema.objects.get_or_create(content=content)
    schema.schema_auto = getattr(location, "schema_auto", True)
    schema.schema_type = getattr(location, "schema_type", "") or ""
    schema.save()
    return content


def sync_global_from_site_setting(site, *, actor=None) -> SEOGlobalSettings:
    global_seo = SEOGlobalSettings.load()
    mapping = {
        "website_name": site.resolved_website_name(),
        "website_url": getattr(site, "website_url", "") or "",
        "website_language": site.resolved_website_language(),
        "website_description": site.resolved_website_description(),
        "business_name": site.resolved_business_name(),
        "business_type": getattr(site, "business_type", "") or "RealEstateAgent",
        "contact_email": site.email or "",
        "contact_phone": site.phone or "",
        "business_address": site.address or "",
        "default_canonical_base": getattr(site, "default_canonical_base", "") or "",
        "default_robots": site.resolved_default_robots(),
        "default_meta_description_template": getattr(site, "default_meta_description_template", "") or "",
        "sitemap_enabled": getattr(site, "sitemap_enabled", True),
        "robots_extra": getattr(site, "robots_extra", "") or "",
        "ai_crawler_rules": getattr(site, "ai_crawler_rules", "") or "",
        "https_enforcement": getattr(site, "https_enforcement", True),
        "trailing_slash": getattr(site, "trailing_slash", True),
        "organization_schema_enabled": getattr(site, "organization_schema_enabled", True),
        "website_schema_enabled": getattr(site, "website_schema_enabled", True),
        "global_entity_id": getattr(site, "global_entity_id", "") or "",
        "schema_default_language": getattr(site, "schema_default_language", "") or "en-IN",
        "facebook_url": site.facebook_url or "",
        "instagram_url": site.instagram_url or "",
        "linkedin_url": site.linkedin_url or "",
        "youtube_url": site.youtube_url or "",
        "x_url": site.x_url or "",
        "pinterest_url": getattr(site, "pinterest_url", "") or "",
        "llms_extra": getattr(site, "llms_extra", "") or "",
        "logo_url": getattr(site, "schema_logo_url", "") or "",
    }
    for key, value in mapping.items():
        setattr(global_seo, key, value)
    if getattr(site, "logo", None):
        try:
            global_seo.logo_url = site.logo.url
        except ValueError:
            pass
    if getattr(site, "favicon", None):
        try:
            global_seo.favicon_url = site.favicon.url
        except ValueError:
            pass
    if getattr(site, "default_og_image", None):
        try:
            global_seo.default_og_image_url = site.default_og_image.url
        except ValueError:
            pass
    global_seo.save()
    log_audit(None, actor=actor, action="global_sync", note="Synced from SiteSetting")
    return global_seo


def suggest_internal_links_for_content(content: SEOContent, *, limit: int = 5) -> list[SEOInternalLink]:
    peers = (
        SEOContent.objects.exclude(pk=content.pk)
        .exclude(path="")
        .order_by("-updated_at")[:40]
    )
    created = []
    for peer in peers:
        if content.internal_links.filter(target_content=peer).exists():
            continue
        link = SEOInternalLink.objects.create(
            content=content,
            target_content=peer,
            target_url=peer.path,
            anchor_text=peer.title or peer.path,
            reason="Related indexed page",
            is_suggested=True,
            is_accepted=False,
        )
        created.append(link)
        if len(created) >= limit:
            break
    return created


def content_id_for(obj) -> str:
    content = ensure_content(obj)
    return str(content.content_id)
