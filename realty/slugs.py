"""Shared slug helpers for public + CRM content URLs."""

from __future__ import annotations

from django.contrib.contenttypes.models import ContentType
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.text import slugify

from .editorial import unique_slug

# Static path segments that must never be claimed as content slugs.
RESERVED_SLUGS = frozenset(
    {
        "new",
        "add",
        "create",
        "edit",
        "delete",
        "archive",
        "status",
        "bulk",
        "export",
        "feed",
        "search",
        "media",
        "preview",
        "autosave",
        "history",
        "site",
        "images",
        "floor-plans",
        "all",
        "login",
        "logout",
        "admin",
        "dashboard",
        "api",
        "static",
        "media-library",
    }
)


def normalize_slug(value, *, fallback="item", max_length=180):
    """Slugify text and keep the whole title, up to the field limit."""
    limit = max_length or 180
    slug = slugify((value or "").strip())[:limit]
    return slug or slugify(fallback)[:limit] or "item"


def is_reserved_slug(slug):
    return (slug or "").strip().lower() in RESERVED_SLUGS


def slug_max_length(model):
    field = model._meta.get_field("slug")
    return field.max_length or 50


def make_unique_slug(model, base, *, exclude_pk=None, fallback="item"):
    """Generate a unique, non-reserved slug for model, as long as its slug field allows."""
    limit = slug_max_length(model)
    candidate = normalize_slug(base, fallback=fallback, max_length=limit)
    if is_reserved_slug(candidate):
        candidate = normalize_slug(f"{candidate}-page", max_length=limit)
    return unique_slug(model, candidate, exclude_pk=exclude_pk, max_length=limit)


def fetch_slug(qs, token, *, slug_field="slug"):
    """Exact slug, numeric pk, or the single longer slug that starts with this one.

    A shorter unique prefix (an older or cut-off link) is treated as legacy so
    the caller can 301 to the full slug.
    """
    token = (token or "").strip()
    if not token:
        return None, False
    obj = qs.filter(**{slug_field: token}).first()
    if obj is not None:
        return obj, False
    if token.isdigit():
        obj = qs.filter(pk=int(token)).first()
        if obj is not None:
            return obj, True
    if len(token) >= 8:
        matches = list(qs.filter(**{f"{slug_field}__startswith": f"{token}-"})[:2])
        if len(matches) == 1:
            return matches[0], True
    return None, False


def get_slug_object(request, qs, slug, *, viewname, url_kwarg="slug", **extra):
    """Return the object, or a 301 when the URL slug is a unique shorter prefix or an old slug."""
    token = (slug or "").strip()
    if not token:
        raise Http404("Not found")
    obj, legacy = fetch_slug(qs, token)
    if obj is None:
        redirected_obj = lookup_slug_redirect(qs.model, token)
        if redirected_obj is not None:
            obj = qs.filter(pk=redirected_obj.pk).first() or redirected_obj
            legacy = True
    if obj is None:
        raise Http404("Not found")
    if legacy and not token.isdigit():
        redirected = maybe_canonical_slug_redirect(
            request, viewname, obj, url_kwarg=url_kwarg, **extra
        )
        if redirected is not None:
            return redirected
    return obj


def resolve_by_slug_or_pk(model, value, *, slug_field="slug"):
    """
    Resolve a content object from a URL token.

    Prefer exact slug match. If the token is numeric and no slug matches,
    fall back to primary key (legacy CRM / public URLs). A unique longer
    slug that starts with the token also resolves.

    Returns (obj, is_legacy).
    """
    token = (value or "").strip()
    if not token:
        raise Http404("Not found")
    obj, legacy = fetch_slug(model.objects.all(), token, slug_field=slug_field)
    if obj is not None:
        return obj, legacy
    redirected = lookup_slug_redirect(model, token)
    if redirected is not None:
        return redirected, True
    raise Http404("Not found")


def lookup_slug_redirect(model, old_slug):
    from .models import Article, ArticleSlugRedirect, ContentSlugRedirect

    if model is Article or getattr(model, "__name__", "") == "Article":
        row = ArticleSlugRedirect.objects.filter(old_slug=old_slug).select_related("article").first()
        return row.article if row else None

    ct = ContentType.objects.get_for_model(model)
    row = (
        ContentSlugRedirect.objects.filter(content_type=ct, old_slug=old_slug)
        .order_by("-id")
        .first()
    )
    if not row:
        return None
    return model.objects.filter(pk=row.object_id).first()


def record_content_slug_redirect(obj, old_slug):
    """Remember a previous public/CRM slug when an admin changes it."""
    from .models import ContentSlugRedirect

    new_slug = getattr(obj, "slug", "") or ""
    old_slug = (old_slug or "").strip()
    if not old_slug or old_slug == new_slug:
        return
    ct = ContentType.objects.get_for_model(obj.__class__)
    ContentSlugRedirect.objects.update_or_create(
        content_type=ct,
        old_slug=old_slug,
        defaults={"object_id": obj.pk},
    )
    ContentSlugRedirect.objects.filter(content_type=ct, old_slug=new_slug).delete()


def maybe_canonical_slug_redirect(request, viewname, obj, *, url_kwarg="slug", **extra_kwargs):
    """
    For GET (and HEAD) requests only: 301 to the object's canonical slug URL.
    Returns an HttpResponseRedirect or None.
    """
    if request.method not in {"GET", "HEAD"}:
        return None
    slug = getattr(obj, "slug", "") or ""
    if not slug:
        return None
    kwargs = {url_kwarg: slug, **extra_kwargs}
    url = reverse(viewname, kwargs=kwargs)
    query = request.META.get("QUERY_STRING", "")
    if query:
        url = f"{url}?{query}"
    return redirect(url, permanent=True)


def connect_slug_change_signals():
    """Record ContentSlugRedirect when Project/Builder/Location/InsightCategory slugs change."""
    from django.db.models.signals import pre_save

    from .models import Builder, InsightCategory, Location, Project

    def _tracker(sender, instance, **kwargs):
        if not instance.pk:
            return
        old = sender.objects.filter(pk=instance.pk).values_list("slug", flat=True).first()
        if old and old != instance.slug:
            # Stash for post-save after PK/slug are durable.
            instance._previous_slug_for_redirect = old

    def _recorder(sender, instance, **kwargs):
        old = getattr(instance, "_previous_slug_for_redirect", None)
        if old:
            record_content_slug_redirect(instance, old)
            delattr(instance, "_previous_slug_for_redirect")

    from django.db.models.signals import post_save

    for model in (Project, Builder, Location, InsightCategory):
        pre_save.connect(_tracker, sender=model, weak=False, dispatch_uid=f"slug_track_{model.__name__}")
        post_save.connect(_recorder, sender=model, weak=False, dispatch_uid=f"slug_record_{model.__name__}")
