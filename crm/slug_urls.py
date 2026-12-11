"""Helpers for CRM views that resolve content by slug (with legacy pk support)."""

from django.db.models import QuerySet
from django.http import Http404, HttpResponse, HttpResponseRedirect, HttpResponsePermanentRedirect

from realty.slugs import maybe_canonical_slug_redirect, resolve_by_slug_or_pk


def get_content_or_redirect(request, model_or_qs, value, *, viewname, url_kwarg="slug", **extra):
    """
    Resolve model by slug or legacy pk.
    On GET/HEAD with a legacy token, return a 301 redirect response.
    Otherwise return the object.
    """
    if isinstance(model_or_qs, QuerySet):
        model = model_or_qs.model
        qs = model_or_qs
    else:
        model = model_or_qs
        qs = model.objects.all()

    token = (value or "").strip()
    if not token:
        raise Http404("Not found")

    obj = qs.filter(slug=token).first()
    legacy = False
    if obj is None and token.isdigit():
        obj = qs.filter(pk=int(token)).first()
        legacy = obj is not None
    if obj is None:
        # Former slug → current record
        from realty.slugs import lookup_slug_redirect

        redirected_obj = lookup_slug_redirect(model, token)
        if redirected_obj is not None:
            # Re-fetch through the provided queryset when possible.
            obj = qs.filter(pk=redirected_obj.pk).first() or redirected_obj
            legacy = True
    if obj is None:
        raise Http404("Not found")

    # Former slugs 301 to the current slug URL. Numeric pk tokens still resolve
    # for legacy CRM bookmarks/tests without forcing a redirect (avoids breaking
    # POST workflows that post back to the same pk URL).
    if legacy and not token.isdigit():
        redirected = maybe_canonical_slug_redirect(
            request, viewname, obj, url_kwarg=url_kwarg, **extra
        )
        if redirected is not None:
            return redirected
    return obj


def is_redirect(response):
    """True for Django redirect responses (301/302), including permanent redirects."""
    if isinstance(response, (HttpResponseRedirect, HttpResponsePermanentRedirect)):
        return True
    # redirect(..., permanent=True) returns HttpResponsePermanentRedirect, which does
    # not subclass HttpResponseRedirect — also accept any redirect status on HttpResponse.
    return isinstance(response, HttpResponse) and getattr(response, "status_code", None) in {301, 302, 303, 307, 308}
