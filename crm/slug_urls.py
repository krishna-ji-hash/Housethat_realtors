"""Helpers for CRM views that resolve content by slug (with legacy pk support)."""

from django.db.models import QuerySet
from django.http import HttpResponse, HttpResponseRedirect, HttpResponsePermanentRedirect

from realty.slugs import get_slug_object


def get_content_or_redirect(request, model_or_qs, value, *, viewname, url_kwarg="slug", **extra):
    """
    Resolve model by slug, legacy pk, or a unique shorter prefix of the real slug.
    On GET/HEAD with a legacy token, return a 301 redirect response.
    Otherwise return the object.
    """
    if isinstance(model_or_qs, QuerySet):
        qs = model_or_qs
    else:
        qs = model_or_qs.objects.all()
    return get_slug_object(request, qs, value, viewname=viewname, url_kwarg=url_kwarg, **extra)


def is_redirect(response):
    """True for Django redirect responses (301/302), including permanent redirects."""
    if isinstance(response, (HttpResponseRedirect, HttpResponsePermanentRedirect)):
        return True
    # redirect(..., permanent=True) returns HttpResponsePermanentRedirect, which does
    # not subclass HttpResponseRedirect — also accept any redirect status on HttpResponse.
    return isinstance(response, HttpResponse) and getattr(response, "status_code", None) in {301, 302, 303, 307, 308}
