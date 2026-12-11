from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import index as sitemap_index
from django.contrib.sitemaps.views import sitemap
from django.http import Http404
from django.urls import include, path
from django.views.generic import RedirectView

from realty.sitemaps import (
    ArticleSitemap,
    BuilderSitemap,
    ImageSitemap,
    LocationSitemap,
    ProjectSitemap,
    StaticViewSitemap,
)
from realty.views import favicon_ico, llms_txt, robots_txt

sitemaps = {
    "static": StaticViewSitemap,
    "projects": ProjectSitemap,
    "articles": ArticleSitemap,
    "locations": LocationSitemap,
    "builders": BuilderSitemap,
    "images": ImageSitemap,
}


def _sitemaps_enabled():
    from realty.models import SiteSetting

    try:
        return SiteSetting.load().sitemap_enabled
    except Exception:
        return True


def sitemap_index_view(request, *args, **kwargs):
    if not _sitemaps_enabled():
        raise Http404("Sitemaps are disabled in Global SEO Settings.")
    return sitemap_index(request, *args, **kwargs)


def sitemap_section_view(request, *args, **kwargs):
    if not _sitemaps_enabled():
        raise Http404("Sitemaps are disabled in Global SEO Settings.")
    return sitemap(request, *args, **kwargs)


handler403 = "crm.views.permission_denied"

urlpatterns = [
    # Staff sign in through the dashboard so rate limiting and MFA apply to Django admin too.
    path("login/", RedirectView.as_view(pattern_name="crm:login", query_string=True)),
    path("accounts/login/", RedirectView.as_view(pattern_name="crm:login", query_string=True)),
    path("admin/login/", RedirectView.as_view(pattern_name="crm:login", query_string=True)),
    path("admin/", RedirectView.as_view(pattern_name="crm:dashboard"), name="admin_home_redirect"),
    path("admin/", admin.site.urls),
    path("dashboard/", include("crm.urls")),
    path("favicon.ico", favicon_ico, name="favicon"),
    path("robots.txt", robots_txt, name="robots"),
    path("llms.txt", llms_txt, name="llms_txt"),
    path("sitemap.xml", sitemap_index_view, {"sitemaps": sitemaps}, name="sitemap"),
    path(
        "sitemap-<section>.xml",
        sitemap_section_view,
        {"sitemaps": sitemaps, "template_name": "realty/sitemap.xml"},
        name="django.contrib.sitemaps.views.sitemap",
    ),
    path("", include("realty.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
